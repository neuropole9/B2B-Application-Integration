"""Scrape Arcot COB product pages and write an idempotent PostgreSQL import.

The public Arcot pages expose COB model/specification data but no published
prices. Generated SQL therefore creates missing catalogue products with
PRICE_REQUIRED/0.00 and preserves any existing non-zero local prices.
"""
from __future__ import annotations

import argparse
from html.parser import HTMLParser
import json
import re
from pathlib import Path
from time import sleep
from urllib.parse import urljoin
from urllib.request import Request, urlopen


INDEX_URL = "https://arcotindia.com/cobs-product"
BASE_URL = "https://arcotindia.com/"


SPEC_KEYS = {
    "model no": "model_no",
    "wattage": "wattage",
    "input voltage": "input_voltage",
    "cct": "cct",
    "cri": "cri",
    "beam angle": "beam_angle",
    "reflector color": "reflector_color",
    "body color": "body_color",
    "size": "size",
    "cutout": "cutout",
    "led make": "led_make",
    "led source": "led_source",
    "operating temperature": "operating_temperature",
    "burning hours": "rated_life",
    "rated life": "rated_life",
    "ip rating": "ip_rating",
    "driver": "driver",
    "protocols": "protocols",
    "warranty": "warranty",
    "body material": "body_material",
    "color": "color",
}


LABELS = {
    "wattage": "Wattage",
    "input_voltage": "Input Voltage",
    "cct": "CCT",
    "cri": "CRI",
    "beam_angle": "Beam Angle",
    "reflector_color": "Reflector Color",
    "body_color": "Body Color",
    "size": "Size",
    "cutout": "Cutout",
    "led_make": "LED Make",
    "led_source": "LED Source",
    "operating_temperature": "Operating Temperature",
    "rated_life": "Rated Life",
    "ip_rating": "IP Rating",
    "driver": "Driver",
    "protocols": "Control Protocols",
    "warranty": "Warranty",
    "body_material": "Body Material",
    "color": "Color",
    "source_url": "Source URL",
}


class TextParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.hrefs: list[str] = []
        self.text: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "a":
            href = dict(attrs).get("href")
            if href:
                self.hrefs.append(href)

    def handle_data(self, data: str) -> None:
        value = " ".join(data.replace("\xa0", " ").split())
        if value:
            self.text.append(value)


def fetch(url: str) -> str:
    request = Request(url, headers={"User-Agent": "AlphaNumeric-local-catalogue-import/5.1.1"})
    with urlopen(request, timeout=30) as response:
        return response.read().decode("utf-8", errors="replace")


def clean(value: str) -> str:
    return " ".join(value.replace("\xa0", " ").split()).strip()


def normalized_label(value: str) -> str:
    value = re.sub(r"\s+", " ", value.replace("|", " ").strip().strip(":")).lower()
    return value


def spec_key(label: str) -> str:
    normalized = normalized_label(label)
    if normalized in SPEC_KEYS:
        return SPEC_KEYS[normalized]
    return re.sub(r"[^a-z0-9]+", "_", normalized).strip("_")[:80]


def sql_literal(value: str | None) -> str:
    if value is None:
        return "NULL"
    return "'" + value.replace("'", "''") + "'"


def sql_json(value: object) -> str:
    return sql_literal(json.dumps(value, ensure_ascii=False, sort_keys=True))


def discover_urls(index_html: str) -> list[str]:
    parser = TextParser()
    parser.feed(index_html)
    found: dict[int, str] = {}
    for href in parser.hrefs:
        match = re.search(r"cobs-(\d+)(?:\.html)?(?:[?#].*)?$", href)
        if match:
            number = int(match.group(1))
            found[number] = urljoin(BASE_URL, f"cobs-{number}")
    return [found[number] for number in sorted(found)]


def parse_product(url: str, html: str) -> dict:
    parser = TextParser()
    parser.feed(html)
    tokens = parser.text
    model_match = re.search(r"cobs-(\d+)", url)
    fallback_model = f"CA{int(model_match.group(1))}" if model_match else None
    specs: dict[str, str] = {}
    for index, token in enumerate(tokens[:-1]):
        label = normalized_label(token)
        if label not in SPEC_KEYS:
            continue
        key = SPEC_KEYS[label]
        value = clean(tokens[index + 1])
        if key and key != "model_no" and value:
            specs[key] = value
    model = fallback_model
    for index, token in enumerate(tokens[:-1]):
        if normalized_label(token) == "model no":
            model = clean(tokens[index + 1]).upper()
            break
    color = None
    for token in tokens:
        match = re.match(r"Color:\s*(.+)$", token, re.I)
        if match:
            color = clean(match.group(1))
            specs.setdefault("color", color)
            break
    lead = next((item for item in tokens if "COB luminaire" in item), None)
    tagline = next((item for item in tokens if "Customizable" in item and "|" in item), None)
    specs["source_url"] = url
    return {
        "model": model or fallback_model or url.rsplit("/", 1)[-1].upper(),
        "source_url": url,
        "color": color or "",
        "lead": clean(lead) if lead else "",
        "tagline": clean(tagline) if tagline else "",
        "specs": specs,
    }


def write_sql(products: list[dict], path: Path) -> None:
    keys = sorted({key for product in products for key in product["specs"] if key != "model_no"})
    definition_rows = [
        (
            key,
            LABELS.get(key, key.replace("_", " ").title()),
            10 + index * 10,
            "true" if key in {"wattage", "input_voltage", "cct", "cri", "beam_angle", "cutout", "ip_rating", "protocols", "warranty"} else "false",
            "true" if key not in {"source_url"} else "false",
        )
        for index, key in enumerate(keys)
    ]
    values_sql = ",\n".join(
        "    ({model}, {source}, {color}, {lead}, {tagline}, {specs}::jsonb)".format(
            model=sql_literal(product["model"]),
            source=sql_literal(product["source_url"]),
            color=sql_literal(product["color"]),
            lead=sql_literal(product["lead"]),
            tagline=sql_literal(product["tagline"]),
            specs=sql_json(product["specs"]),
        )
        for product in products
    )
    definitions_sql = ",\n".join(
        "            ({key}, {label}, {order}, {quote}, {search})".format(
            key=sql_literal(key),
            label=sql_literal(label),
            order=order,
            quote=quote,
            search=search,
        )
        for key, label, order, quote, search in definition_rows
    )
    sql = f"""-- Generated by backend/scripts/import_arcot_cobs_live.py
-- Source: {INDEX_URL}
-- Product pages discovered: {len(products)}
-- Public prices were not present in the source pages; missing local prices stay PRICE_REQUIRED.

BEGIN;

CREATE TEMP TABLE arcot_cob_live (
    model_number text PRIMARY KEY,
    source_url text NOT NULL,
    color text,
    lead_text text,
    tagline text,
    specs jsonb NOT NULL
) ON COMMIT DROP;

INSERT INTO arcot_cob_live (model_number, source_url, color, lead_text, tagline, specs)
VALUES
{values_sql};

DO $import$
DECLARE
    v_lights_category_id text;
    v_cob_category_id text;
    v_family_id text;
    v_conflicting_skus text;
    v_final_count integer;
BEGIN
    SELECT string_agg(p.sku, ', ' ORDER BY p.sku)
      INTO v_conflicting_skus
      FROM products p
     WHERE p.sku IN (SELECT 'ARCOT-COB-' || s.model_number FROM arcot_cob_live s)
       AND (p.workspace <> 'LIGHTING' OR COALESCE(p.manufacturer, '') <> 'Arcot India Private Limited');

    IF v_conflicting_skus IS NOT NULL THEN
        RAISE EXCEPTION 'Import stopped: these SKUs already belong to unrelated records: %', v_conflicting_skus;
    END IF;

    SELECT id INTO v_lights_category_id
      FROM categories
     WHERE workspace = 'LIGHTING' AND parent_id IS NULL AND lower(name) = 'lights'
     ORDER BY created_at, id
     LIMIT 1;

    IF v_lights_category_id IS NULL THEN
        v_lights_category_id := gen_random_uuid()::text;
        INSERT INTO categories (
            id, workspace, name, slug, parent_id, short_description, full_description,
            catalogue_visible, customer_visible, search_visible, page_title, meta_description,
            status, sort_order, created_at, updated_at
        ) VALUES (
            v_lights_category_id, 'LIGHTING', 'Lights', 'lights', NULL,
            'Indoor and architectural lighting products.',
            'Lighting products organized by technology and installation type.',
            true, true, true, 'Lights', 'Lighting products and configurable luminaires.',
            'ACTIVE', 10, now(), now()
        );
    END IF;

    SELECT id INTO v_cob_category_id
      FROM categories
     WHERE workspace = 'LIGHTING' AND parent_id = v_lights_category_id AND lower(name) = 'cob'
     ORDER BY created_at, id
     LIMIT 1;

    IF v_cob_category_id IS NULL THEN
        v_cob_category_id := gen_random_uuid()::text;
        INSERT INTO categories (
            id, workspace, name, slug, parent_id, short_description, full_description,
            catalogue_visible, customer_visible, search_visible, page_title, meta_description,
            status, sort_order, created_at, updated_at
        ) VALUES (
            v_cob_category_id, 'LIGHTING', 'COB', 'cob', v_lights_category_id,
            'Chip-on-board luminaires for focused architectural lighting.',
            'Configurable COB luminaires for residential, retail, hospitality and commercial applications.',
            true, true, true, 'COB Luminaires',
            'High-CRI COB luminaires with configurable wattage, optics, CCT and controls.',
            'ACTIVE', 10, now(), now()
        );
    END IF;

    INSERT INTO product_families (
        id, workspace, category_id, name, slug, brand, short_description, full_description,
        features, applications, suitability_guidance, status, created_at, updated_at
    ) VALUES (
        gen_random_uuid()::text, 'LIGHTING', v_cob_category_id, 'Arcot COB Series',
        'arcot-cob-series', 'Arcot',
        'Configurable high-CRI COB luminaires in black or white aluminium bodies.',
        'Arcot COB luminaires imported from the public Arcot catalogue. Public prices were not published on the source pages.',
        '["High CRI above 90", "Multiple beam-angle choices", "Selectable CCT", "Black or white aluminium body", "Multiple driver and control options"]'::json,
        '["Residential lighting", "Retail and showroom lighting", "Hospitality lighting", "Office lighting", "Architectural accent lighting"]'::json,
        'Confirm the final wattage, dimensions, cutout, IP rating, driver, control protocol and commercial price before quotation.',
        'ACTIVE', now(), now()
    )
    ON CONFLICT (workspace, slug)
    DO UPDATE SET
        category_id = EXCLUDED.category_id,
        name = EXCLUDED.name,
        brand = EXCLUDED.brand,
        short_description = EXCLUDED.short_description,
        full_description = EXCLUDED.full_description,
        features = EXCLUDED.features,
        applications = EXCLUDED.applications,
        suitability_guidance = EXCLUDED.suitability_guidance,
        status = 'ACTIVE',
        updated_at = now()
    RETURNING id INTO v_family_id;

    WITH definitions (spec_key, label, sort_order, show_in_quotation_pdf, searchable) AS (
        VALUES
{definitions_sql}
    )
    INSERT INTO product_spec_definitions (
        id, category_id, workspace, product_family_id, spec_key, label, help_text,
        group_name, filterable, comparable, variation_axis, show_in_technical_pdf,
        data_type, unit, allowed_units, default_value, min_value, max_value, precision,
        required, allowed_values, sort_order, show_in_catalogue, show_in_project_book,
        show_in_quotation_pdf, show_in_customer_portal, show_in_room_picker,
        show_in_exports, searchable, status
    )
    SELECT
        gen_random_uuid()::text, v_cob_category_id, 'LIGHTING', v_family_id,
        d.spec_key, d.label, NULL,
        'GENERAL', d.searchable, d.searchable, false, true,
        'text', NULL, '[]'::json, NULL, NULL, NULL,
        NULL, false, '[]'::json, d.sort_order, true, true,
        d.show_in_quotation_pdf, true, true, true, d.searchable, 'ACTIVE'
    FROM definitions d
    ON CONFLICT (workspace, category_id, product_family_id, spec_key)
    DO UPDATE SET
        label = EXCLUDED.label,
        group_name = EXCLUDED.group_name,
        filterable = EXCLUDED.filterable,
        comparable = EXCLUDED.comparable,
        variation_axis = EXCLUDED.variation_axis,
        show_in_technical_pdf = EXCLUDED.show_in_technical_pdf,
        data_type = EXCLUDED.data_type,
        sort_order = EXCLUDED.sort_order,
        show_in_catalogue = EXCLUDED.show_in_catalogue,
        show_in_project_book = EXCLUDED.show_in_project_book,
        show_in_quotation_pdf = EXCLUDED.show_in_quotation_pdf,
        show_in_customer_portal = EXCLUDED.show_in_customer_portal,
        show_in_room_picker = EXCLUDED.show_in_room_picker,
        show_in_exports = EXCLUDED.show_in_exports,
        searchable = EXCLUDED.searchable,
        status = 'ACTIVE';

    INSERT INTO products (
        id, workspace, category_id, family_id, sku, name, internal_name,
        description, full_description, brand, manufacturer, variant_name, model_number,
        search_tags, highlights, features, applications, installation_summary,
        care_guide, warranty_summary, internal_notes, status, on_hand, reserved,
        reorder_level, unit, price, cost, mrp_price, project_price, dealer_price,
        reseller_price, currency, minimum_order_quantity, pricing_status, tax_rate,
        hsn_sac, specs, images, lead_time_days, warranty, created_at, updated_at
    )
    SELECT
        gen_random_uuid()::text,
        'LIGHTING',
        v_cob_category_id,
        v_family_id,
        'ARCOT-COB-' || s.model_number,
        'Arcot COB ' || s.model_number,
        'Arcot COB ' || s.model_number,
        COALESCE(NULLIF(s.lead_text, ''), 'Arcot COB luminaire from the public Arcot catalogue.'),
        concat_ws(' ', NULLIF(s.lead_text, ''), NULLIF(s.tagline, '')),
        'Arcot',
        'Arcot India Private Limited',
        s.model_number,
        s.model_number,
        json_build_array('Arcot', 'COB', lower(s.model_number), 'lighting'),
        json_build_array(
            COALESCE(s.specs ->> 'wattage', 'Configurable wattage'),
            COALESCE(s.specs ->> 'cri', 'High CRI'),
            COALESCE(s.specs ->> 'cct', 'Selectable CCT'),
            COALESCE(s.specs ->> 'ip_rating', 'IP rating to confirm')
        ),
        '["Multiple beam-angle choices", "Black or white body options", "Configurable driver and control protocols", "Aluminium body"]'::json,
        '["Homes", "Offices", "Retail and showrooms", "Hotels and hospitality", "Architectural accent lighting"]'::json,
        concat('Confirm final configuration and prepare the listed cutout before installation. Source: ', s.source_url),
        'Disconnect power before cleaning or inspection. Use a soft dry or lightly damp cloth and avoid abrasive chemicals.',
        COALESCE(s.specs ->> 'warranty', 'Confirm final warranty terms before sale.'),
        concat('Imported from ', s.source_url, ' on 2026-10-05. Public price was not published; local price requires review.'),
        'ACTIVE',
        0.00,
        0.00,
        0.00,
        'Nos',
        0.00,
        NULL,
        NULL,
        NULL,
        NULL,
        NULL,
        'INR',
        1.00,
        'PRICE_REQUIRED',
        18.00,
        NULL,
        s.specs,
        '[]'::json,
        NULL,
        NULLIF(s.specs ->> 'warranty', ''),
        now(),
        now()
    FROM arcot_cob_live s
    ON CONFLICT (sku)
    DO UPDATE SET
        workspace = EXCLUDED.workspace,
        category_id = EXCLUDED.category_id,
        family_id = EXCLUDED.family_id,
        name = EXCLUDED.name,
        internal_name = EXCLUDED.internal_name,
        description = EXCLUDED.description,
        full_description = EXCLUDED.full_description,
        brand = EXCLUDED.brand,
        manufacturer = EXCLUDED.manufacturer,
        variant_name = EXCLUDED.variant_name,
        model_number = EXCLUDED.model_number,
        search_tags = EXCLUDED.search_tags,
        highlights = EXCLUDED.highlights,
        features = EXCLUDED.features,
        applications = EXCLUDED.applications,
        installation_summary = EXCLUDED.installation_summary,
        care_guide = EXCLUDED.care_guide,
        warranty_summary = EXCLUDED.warranty_summary,
        internal_notes = EXCLUDED.internal_notes,
        status = 'ACTIVE',
        unit = EXCLUDED.unit,
        pricing_status = CASE
            WHEN products.price IS NOT NULL AND products.price > 0 THEN products.pricing_status
            ELSE 'PRICE_REQUIRED'
        END,
        price = CASE
            WHEN products.price IS NOT NULL AND products.price > 0 THEN products.price
            ELSE EXCLUDED.price
        END,
        tax_rate = CASE
            WHEN products.price IS NOT NULL AND products.price > 0 THEN products.tax_rate
            ELSE EXCLUDED.tax_rate
        END,
        specs = EXCLUDED.specs,
        warranty = EXCLUDED.warranty,
        updated_at = now()
    WHERE products.workspace = 'LIGHTING'
      AND products.manufacturer = 'Arcot India Private Limited';

    INSERT INTO product_spec_values (id, product_id, definition_id, value, created_at, updated_at)
    SELECT
        gen_random_uuid()::text,
        p.id,
        d.id,
        json_build_object('value', p.specs ->> d.spec_key, 'unit', d.unit, 'type', d.data_type),
        now(),
        now()
    FROM products p
    JOIN product_spec_definitions d
      ON d.workspace = p.workspace
     AND d.category_id = p.category_id
     AND d.product_family_id = p.family_id
     AND d.status = 'ACTIVE'
    WHERE p.workspace = 'LIGHTING'
      AND p.manufacturer = 'Arcot India Private Limited'
      AND p.sku IN (SELECT 'ARCOT-COB-' || s.model_number FROM arcot_cob_live s)
      AND p.specs ->> d.spec_key IS NOT NULL
    ON CONFLICT (product_id, definition_id)
    DO UPDATE SET value = EXCLUDED.value, updated_at = now();

    INSERT INTO product_models (
        id, workspace, family_id, name, model_number, internal_name, brand,
        manufacturer, description, short_description, status, warranty,
        lead_time_days, minimum_order_quantity, tax_rate, sku_template,
        variation_axes, sort_order, created_at, updated_at
    )
    SELECT
        gen_random_uuid()::text,
        p.workspace,
        p.family_id,
        p.name,
        p.model_number,
        p.internal_name,
        p.brand,
        p.manufacturer,
        p.description,
        left(p.description, 500),
        p.status,
        p.warranty,
        p.lead_time_days,
        p.minimum_order_quantity,
        p.tax_rate,
        '{{MODEL}}',
        '[]'::json,
        0,
        now(),
        now()
    FROM products p
    WHERE p.workspace = 'LIGHTING'
      AND p.manufacturer = 'Arcot India Private Limited'
      AND p.sku IN (SELECT 'ARCOT-COB-' || s.model_number FROM arcot_cob_live s)
      AND p.product_model_id IS NULL
      AND NOT EXISTS (
          SELECT 1 FROM product_models pm
          WHERE pm.workspace = p.workspace AND pm.model_number = p.model_number
      );

    UPDATE products p
       SET product_model_id = pm.id,
           updated_at = now()
      FROM product_models pm
     WHERE p.workspace = pm.workspace
       AND p.family_id = pm.family_id
       AND p.model_number = pm.model_number
       AND p.workspace = 'LIGHTING'
       AND p.manufacturer = 'Arcot India Private Limited'
       AND p.sku IN (SELECT 'ARCOT-COB-' || s.model_number FROM arcot_cob_live s)
       AND p.product_model_id IS NULL;

    SELECT count(*) INTO v_final_count
      FROM products p
     WHERE p.workspace = 'LIGHTING'
       AND p.manufacturer = 'Arcot India Private Limited'
       AND p.sku IN (SELECT 'ARCOT-COB-' || s.model_number FROM arcot_cob_live s);

    IF v_final_count <> (SELECT count(*) FROM arcot_cob_live) THEN
        RAISE EXCEPTION 'Import validation failed: expected % Arcot COB products, found %',
            (SELECT count(*) FROM arcot_cob_live), v_final_count;
    END IF;
END
$import$;

COMMIT;

SELECT
    count(*) AS imported_count,
    count(*) FILTER (WHERE price = 0 AND pricing_status = 'PRICE_REQUIRED') AS prices_required,
    min(model_number) AS first_model,
    max(model_number) AS last_model
FROM products
WHERE workspace = 'LIGHTING'
  AND manufacturer = 'Arcot India Private Limited'
  AND sku LIKE 'ARCOT-COB-CA%';
"""
    path.write_text(sql, encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=Path("arcot_cobs_import.sql"))
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--delay", type=float, default=0.05)
    args = parser.parse_args()

    index_html = fetch(INDEX_URL)
    urls = discover_urls(index_html)
    if args.limit:
        urls = urls[: args.limit]
    products = []
    for position, url in enumerate(urls, 1):
        html = fetch(url)
        products.append(parse_product(url, html))
        print(f"{position}/{len(urls)} {products[-1]['model']} {url}")
        if args.delay:
            sleep(args.delay)
    write_sql(products, args.output)
    print(f"Wrote {len(products)} products to {args.output}")


if __name__ == "__main__":
    main()
