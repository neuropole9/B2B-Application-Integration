from io import BytesIO
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

from alembic.migration import MigrationContext
from alembic.operations import Operations
from fastapi import FastAPI
from fastapi.testclient import TestClient
import pdfplumber
import pytest
from sqlalchemy import create_engine, inspect
from sqlalchemy.orm import Session

from app.db.base import Base
from app.db.session import get_db
from app.modules.general_quotation.models import GeneralSavedQuotation
from app.modules.general_quotation.pdf_service import (
    build_pdf,
    quotation_boq_heading,
    quotation_date_for_pdf,
)
from app.modules.general_quotation.pdf_router import (
    require_active_user,
    router as pdf_router,
)
from app.modules.general_quotation.router import (
    current_app_user,
    router as quotation_router,
)
from app.modules.general_quotation.schemas import QuotationData
from app.modules.general_quotation.schemas import DEFAULT_COMPANY_FOOTER_ADDRESS
from app.modules.general_quotation.pdf_service import _footer_lines
from app.modules.general_quotation.calculations import calculate_totals, line_base
from app.modules.users.models import User


def quotation_payload(
    quote_number: str = "",
    quote_date: str = "",
    boq_heading: str = "Products BOQ",
    footer_address: str = DEFAULT_COMPANY_FOOTER_ADDRESS,
) -> dict:
    return {
        "data": {
            "columns": [
                {
                    "id": "description",
                    "label": "Description",
                    "kind": "description",
                    "visible": True,
                }
            ],
            "quote": {"quoteNumber": quote_number, "quoteDate": quote_date},
            "boqHeading": boq_heading,
            "company": {"footerLine2": footer_address},
            "abstractItems": [
                {
                    "id": "abstract-1",
                    "description": "Test equipment",
                    "price": 100,
                }
            ],
            "products": [
                {
                    "id": "product-1",
                    "description": "Test equipment",
                    "quantity": 1,
                    "unitPrice": 100,
                }
            ],
        }
    }


def make_test_app(database_path: Path) -> tuple[object, FastAPI]:
    engine = create_engine(
        f"sqlite:///{database_path}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(
        engine,
        tables=[GeneralSavedQuotation.__table__],
    )

    user = User(
        id=1,
        clerk_user_id="general-test-user",
        email="general-test@example.invalid",
        full_name="General Quotation Test User",
        role="employee",
        is_active=True,
    )
    app = FastAPI()
    app.include_router(quotation_router)
    app.include_router(pdf_router)

    def override_db():
        with Session(engine) as db:
            yield db

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[current_app_user] = lambda: user
    app.dependency_overrides[require_active_user] = lambda: user
    return engine, app


def test_general_quotation_operations_and_restart_persistence(tmp_path):
    database_path = tmp_path / "general-quotations.sqlite3"
    engine, app = make_test_app(database_path)

    with TestClient(app) as client:
        created = client.post(
            "/api/general/quotations",
            json={
                "status": "DRAFT",
                **quotation_payload(),
            },
        )
        assert created.status_code == 201
        assert created.json()["data"]["boqHeading"] == "Products BOQ"
        assert (
            created.json()["data"]["company"]["footerLine2"]
            == DEFAULT_COMPANY_FOOTER_ADDRESS
        )
        default_preview = client.post(
            "/api/general/quotation/pdf",
            json=created.json()["data"],
        )
        assert default_preview.status_code == 200
        with pdfplumber.open(BytesIO(default_preview.content)) as generated:
            default_text = "\n".join(
                page.extract_text() or "" for page in generated.pages
            )
        assert "Products BOQ" in default_text
        quotation_id = created.json()["id"]

        autosaved = client.put(
            f"/api/general/quotations/{quotation_id}",
            json={
                "status": "DRAFT",
                **quotation_payload(),
            },
        )
        assert autosaved.status_code == 200

        custom_footer_address = (
            "Custom Office, Suite 12, Madhapur | www.custom.example | "
            "contact@custom.example"
        )
        saved = client.put(
            f"/api/general/quotations/{quotation_id}",
            json={
                "status": "SAVED",
                **quotation_payload(
                    "GQ-TEST-001",
                    "2026-12-09",
                    "Electrical BOQ",
                    custom_footer_address,
                ),
            },
        )
        assert saved.status_code == 200
        assert saved.json()["status"] == "SAVED"

        listing = client.get("/api/general/quotations?limit=500")
        assert listing.status_code == 200
        assert listing.json()["total"] == 1
        assert listing.json()["items"][0]["id"] == quotation_id

        edited = client.get(
            f"/api/general/quotations/{quotation_id}"
        )
        assert edited.status_code == 200
        assert edited.json()["data"]["quote"]["quoteNumber"] == "GQ-TEST-001"
        assert edited.json()["data"]["quote"]["quoteDate"] == "2026-12-09"
        assert edited.json()["data"]["boqHeading"] == "Electrical BOQ"
        assert (
            edited.json()["data"]["company"]["footerLine2"]
            == custom_footer_address
        )

        pdf_payload = edited.json()["data"]
        preview = client.post(
            "/api/general/quotation/pdf",
            json=pdf_payload,
        )
        download = client.post(
            "/api/general/quotation/pdf",
            json=pdf_payload,
        )
        assert preview.status_code == 200
        assert download.status_code == 200
        assert preview.headers["content-type"] == "application/pdf"
        assert download.content.startswith(b"%PDF")
        for pdf in (preview.content, download.content):
            with pdfplumber.open(BytesIO(pdf)) as generated:
                text = "\n".join(page.extract_text() or "" for page in generated.pages)
            assert "09-12-2026" in text
            assert "2026-12-09" not in text
            assert "Electrical BOQ" in text
            assert "PRODUCTS BOQ" not in text
            assert custom_footer_address in text

    engine.dispose()
    restarted_engine, restarted_app = make_test_app(database_path)
    with TestClient(restarted_app) as restarted_client:
        listing_after_restart = restarted_client.get(
            "/api/general/quotations?limit=500"
        )
        assert listing_after_restart.status_code == 200
        assert listing_after_restart.json()["total"] == 1
        reopened = restarted_client.get(
            f"/api/general/quotations/{quotation_id}"
        )
        assert reopened.status_code == 200
        assert reopened.json()["data"]["boqHeading"] == "Electrical BOQ"
        assert (
            reopened.json()["data"]["company"]["footerLine2"]
            == custom_footer_address
        )

        new_quotation = restarted_client.post(
            "/api/general/quotations",
            json={
                "status": "DRAFT",
                **quotation_payload(),
            },
        )
        assert new_quotation.status_code == 201
        assert (
            new_quotation.json()["data"]["company"]["footerLine2"]
            == DEFAULT_COMPANY_FOOTER_ADDRESS
        )

        deleted = restarted_client.delete(
            f"/api/general/quotations/{quotation_id}"
        )
        assert deleted.status_code == 200
        assert deleted.json()["success"] is True
        deleted_new = restarted_client.delete(
            f"/api/general/quotations/{new_quotation.json()['id']}"
        )
        assert deleted_new.status_code == 200
        assert deleted_new.json()["success"] is True

        empty_listing = restarted_client.get(
            "/api/general/quotations?limit=500"
        )
        assert empty_listing.status_code == 200
        assert empty_listing.json()["total"] == 0
    restarted_engine.dispose()


def test_quotation_pdf_date_format_handles_missing_and_invalid_values():
    assert quotation_date_for_pdf(None) == "—"
    assert quotation_date_for_pdf("") == "—"
    assert quotation_date_for_pdf("not-a-date") == "not-a-date"


def test_quotation_pdf_heading_defaults_for_missing_or_blank_values():
    assert QuotationData.model_validate({}).boqHeading == "Products BOQ"
    assert quotation_boq_heading(None) == "Products BOQ"
    assert quotation_boq_heading("") == "Products BOQ"
    assert quotation_boq_heading("  \t ") == "Products BOQ"
    assert quotation_boq_heading("Electrical BOQ") == "Electrical BOQ"


def test_company_footer_defaults_when_missing_or_blank():
    assert QuotationData.model_validate({}).company.footerLine2 == DEFAULT_COMPANY_FOOTER_ADDRESS
    data = QuotationData.model_validate({"company": {"footerLine2": "  \t "}})
    assert _footer_lines(data) == [DEFAULT_COMPANY_FOOTER_ADDRESS]


def test_general_quotation_footer_is_rendered_safely_on_every_generated_page():
    old_address = (
        "320, East Avenue, Fifth Floor, Ayyappa Society Main Rd, "
        "near YSR Statue, Madhapur, Hyderabad, Telangana 500081"
    )
    footer_address = (
        f"{old_address} | www.alphanumericinnovations.com | "
        "sales@aniplgroup.com"
    )
    data = QuotationData.model_validate({
        "company": {
            "footerLine1": "ALPHANUMERIC INNOVATIONS PRIVATE LIMITED",
            "footerLine2": footer_address,
        },
        "quote": {
            "quoteNumber": "GQ-FOOTER-CHECK",
            "quoteDate": "2026-12-09",
        },
        "columns": [
            {"id": "description", "label": "Description", "kind": "description"},
            {"id": "quantity", "label": "Qty", "kind": "quantity"},
            {"id": "unitPrice", "label": "Rate", "kind": "unitPrice"},
            {"id": "amount", "label": "Amount", "kind": "amount"},
        ],
        "products": [
            {
                "id": f"product-{index}",
                "description": f"Fixture product {index} with a detailed description",
                "quantity": 1,
                "unitPrice": 100,
                "gstRate": 18,
            }
            for index in range(120)
        ],
        "terms": [
            {
                "id": f"term-{index}",
                "text": f"Fixture term {index}: " + "review delivery and installation requirements " * 16,
            }
            for index in range(24)
        ],
    })
    footer_lines = _footer_lines(data)
    assert 1 < len(footer_lines) <= 3
    pdf, _ = build_pdf(data)

    with pdfplumber.open(BytesIO(pdf)) as generated:
        assert len(generated.pages) > 2
        for page_number, page in enumerate(generated.pages, 1):
            page_text = page.extract_text() or ""
            assert " ".join(footer_address.split()) in " ".join(page_text.split())
            assert old_address in " ".join(page_text.split())
            assert DEFAULT_COMPANY_FOOTER_ADDRESS not in page_text
            assert "ALPHANUMERIC INNOVATIONS PRIVATE LIMITED" in page_text
            assert "Auto Generated Quote" in page_text
            assert f"Page {page_number}" in page_text
            for line in footer_lines:
                assert line in page_text.splitlines()

            words = page.extract_words()
            footer_words = [
                word for word in words
                if page.height - 70 < word["top"] < page.height - 10
            ]
            address_tops = []
            for line in footer_lines:
                start_word = line.split()[0]
                start = next(
                    word for word in footer_words
                    if word["text"] == start_word
                )
                address_tops.append(start["top"])
                row_words = [
                    word for word in footer_words
                    if abs(word["top"] - start["top"]) < 0.2
                ]
                address_x0 = min(word["x0"] for word in row_words)
                address_x1 = max(word["x1"] for word in row_words)
                assert address_x0 >= 18
                assert address_x1 <= page.width - 18
                assert abs((address_x0 + address_x1) / 2 - page.width / 2) < 1

            assert len(set(round(top, 1) for top in address_tops)) == len(footer_lines)
            auto_generated_top = next(
                word["top"] for word in footer_words
                if word["text"] == "Auto"
            )
            assert max(address_tops) < auto_generated_top - 4


def test_general_quotation_migration_creates_model_table():
    migration_path = (
        Path(__file__).parents[1]
        / "alembic"
        / "versions"
        / "general_quotation_20261205.py"
    )
    spec = spec_from_file_location(
        "general_quotation_20261205",
        migration_path,
    )
    assert spec is not None
    assert spec.loader is not None
    migration = module_from_spec(spec)
    spec.loader.exec_module(migration)

    engine = create_engine("sqlite://")
    with engine.begin() as connection:
        context = MigrationContext.configure(connection)
        with Operations.context(context):
            migration.upgrade()

        inspector = inspect(connection)
        assert inspector.has_table("general_saved_quotations")
        assert {
            column["name"]
            for column in inspector.get_columns("general_saved_quotations")
        } == {
            column.name
            for column in GeneralSavedQuotation.__table__.columns
        }
        assert {
            index["name"]
            for index in inspector.get_indexes("general_saved_quotations")
        } == {
            index.name
            for index in GeneralSavedQuotation.__table__.indexes
        }
    engine.dispose()


def _cost_pair(name: str, include: bool = True) -> tuple[dict, dict]:
    unit_id = f"{name.lower()}-unit"
    total_id = f"{name.lower()}-total"
    return (
        {
            "id": unit_id,
            "label": f"{name} Unit Cost",
            "kind": "customCurrency",
            "calculationType": "unitCostQty",
            "calculationRole": "unitCost",
            "linkedColumnId": total_id,
            "includeInAmount": False,
        },
        {
            "id": total_id,
            "label": f"{name} Total Cost",
            "kind": "customCurrency",
            "calculationType": "unitCostQty",
            "calculationRole": "totalCost",
            "linkedColumnId": unit_id,
            "includeInAmount": include,
        },
    )


def test_dynamic_cost_pairs_calculate_amount_without_trusting_total_values():
    pairs = [
        _cost_pair("Supply"),
        _cost_pair("Installation"),
        _cost_pair("Transportation"),
        _cost_pair("Testing"),
    ]
    columns = [
        {
            "id": "quantity",
            "label": "Qty",
            "kind": "quantity",
        },
        *[column for pair in pairs for column in pair],
        {
            "id": "amount",
            "label": "Amount",
            "kind": "amount",
        },
    ]
    product_data = {
        "id": "dynamic-product",
        "abstractItemId": "part-a",
        "description": "Equipment",
        "quantity": 5,
        "unitPrice": 900000,
        "customValues": {
            "supply-unit": 695000,
            "supply-total": 1,
            "installation-unit": 35000,
            "installation-total": 999999999,
            "transportation-unit": 5000,
            "transportation-total": -5,
            "testing-unit": 2000,
        },
    }
    data = QuotationData.model_validate({
        "includeRateInAmount": False,
        "columns": columns,
        "abstractItems": [{"id": "part-a", "description": "Part A"}],
        "products": [product_data],
    })
    product = data.products[0]
    assert line_base(product, data.columns, data.includeRateInAmount) == 3_685_000

    product.quantity = 10
    assert line_base(product, data.columns, data.includeRateInAmount) == 7_370_000

    data.columns[-4].visible = False
    assert line_base(product, data.columns, data.includeRateInAmount) == 7_370_000
    data.columns[-4].includeInAmount = False
    assert line_base(data.products[0], data.columns, data.includeRateInAmount) == 7_320_000

    data.products[0].amount = 123.45
    assert line_base(data.products[0], data.columns, data.includeRateInAmount) == 123.45

    legacy = QuotationData.model_validate({
        "products": [{
            "id": "legacy-rate-row",
            "quantity": 1,
            "unitPrice": 195000,
        }],
    }).products[0]
    assert line_base(legacy) == 195000
    legacy.amount = 0
    assert line_base(legacy) == 0


def test_existing_custom_columns_can_be_linked_and_parse_indian_currency():
    supply = _cost_pair("Supply")
    installation = _cost_pair("Installation")
    transportation = _cost_pair("Transportation")
    remarks = {
        "id": "remarks",
        "label": "Remarks",
        "kind": "customText",
        "includeInAmount": True,
    }
    columns = [
        {"id": "quantity", "label": "Qty", "kind": "quantity"},
        *supply,
        *installation,
        *transportation,
        remarks,
    ]
    data = QuotationData.model_validate({
        "includeRateInAmount": False,
        "gstEnabled": True,
        "columns": columns,
        "abstractItems": [{"id": "part-a", "description": "Part A"}],
        "products": [{
            "id": "item-1",
            "abstractItemId": "part-a",
            "description": "Equipment",
            "quantity": 1,
            "gstRate": 18,
            "customValues": {
                "supply-unit": "1,95,000",
                "supply-total": "",
                "installation-unit": "35,000",
                "installation-total": "",
                "transportation-unit": "",
                "transportation-total": "",
                "remarks": "Included at site",
            },
        }],
    })
    product = data.products[0]
    assert product.customValues["supply-unit"] == 195000
    assert product.customValues["installation-unit"] == 35000
    assert product.customValues["supply-total"] == 195000
    assert product.customValues["installation-total"] == 35000
    assert line_base(product, data.columns, data.includeRateInAmount) == 230000
    product.quantity = 2
    assert line_base(product, data.columns, data.includeRateInAmount) == 460000
    data = QuotationData.model_validate(data.model_dump(mode="json"))
    product = data.products[0]
    assert data.abstractItems[0].price == 460000
    product.customValues["transportation-unit"] = 10000
    assert line_base(product, data.columns, data.includeRateInAmount) == 480000
    data = QuotationData.model_validate(data.model_dump(mode="json"))
    product = data.products[0]
    assert data.abstractItems[0].price == 480000
    product.quantity = 1
    product.customValues["transportation-unit"] = ""
    totals = calculate_totals(
        data.products,
        data.columns,
        data.includeRateInAmount,
    )
    assert totals["subtotal"] == 230000
    assert totals["gst_total"] == 41400
    assert totals["grand_total"] == 271400

    product.quantity = 5
    product.customValues["supply-unit"] = "6,95,000"
    assert line_base(product, data.columns, data.includeRateInAmount) == 3_650_000
    product.customValues["transportation-unit"] = 5000
    assert line_base(product, data.columns, data.includeRateInAmount) == 3_675_000
    product.quantity = 10
    assert line_base(product, data.columns, data.includeRateInAmount) == 7_350_000

    data.columns[1].label = "Materials Unit Cost"
    assert line_base(product, data.columns, data.includeRateInAmount) == 7_350_000

    product.quantity = 0
    assert line_base(product, data.columns, data.includeRateInAmount) == 0

    decimal_pair = _cost_pair("Decimal")
    decimal_data = QuotationData.model_validate({
        "includeRateInAmount": False,
        "columns": [
            {"id": "quantity", "label": "Qty", "kind": "quantity"},
            *decimal_pair,
        ],
        "products": [{
            "id": "decimal-row",
            "quantity": 3,
            "customValues": {"decimal-unit": "0.1"},
        }],
    })
    assert line_base(
        decimal_data.products[0],
        decimal_data.columns,
        decimal_data.includeRateInAmount,
    ) == 0.3


def test_numeric_column_validation_rejects_malformed_grouping_commas():
    supply = _cost_pair("Supply")
    with pytest.raises(ValueError, match="Invalid number in Supply Unit Cost"):
        QuotationData.model_validate({
            "includeRateInAmount": False,
            "columns": list(supply),
            "products": [{
                "id": "item-1",
                "quantity": 1,
                "customValues": {"supply-unit": "1,9,500"},
            }],
        })


def test_linked_cost_metadata_persists_and_pdf_endpoint_recomputes_totals(tmp_path):
    engine, app = make_test_app(tmp_path / "dynamic-costs.sqlite3")
    supply = _cost_pair("Supply")
    installation = _cost_pair("Installation")
    quotation = {
        "templateId": "classic",
        "includeRateInAmount": False,
        "gstEnabled": False,
        "quote": {"quoteNumber": "GQ-DYNAMIC-TEST"},
        "columns": [
            {"id": "description", "label": "Description", "kind": "description"},
            {"id": "quantity", "label": "Qty", "kind": "quantity"},
            *supply,
            *installation,
            {"id": "amount", "label": "Amount", "kind": "amount"},
        ],
        "abstractItems": [{"id": "part-a", "description": "Part A", "price": 0}],
        "products": [{
            "id": "item-1",
            "abstractItemId": "part-a",
            "description": "Equipment",
            "quantity": 1,
            "unitPrice": 0,
            "customValues": {
                "supply-unit": "1,95,000",
                "supply-total": "",
                "installation-unit": "35,000",
                "installation-total": "",
            },
        }],
    }
    with TestClient(app) as client:
        created = client.post(
            "/api/general/quotations",
            json={"status": "DRAFT", "data": quotation},
        )
        assert created.status_code == 201
        quotation_id = created.json()["id"]

        updated = client.put(
            f"/api/general/quotations/{quotation_id}",
            json={"status": "SAVED", "data": quotation},
        )
        assert updated.status_code == 200
        reopened = client.get(f"/api/general/quotations/{quotation_id}")
        assert reopened.status_code == 200
        saved = reopened.json()["data"]
        assert saved["columns"][2]["calculationRole"] == "unitCost"
        assert saved["columns"][3]["calculationRole"] == "totalCost"
        assert saved["columns"][2]["linkedColumnId"] == "supply-total"
        assert saved["products"][0]["customValues"]["supply-unit"] == 195000
        assert saved["products"][0]["customValues"]["supply-total"] == 195000
        assert saved["products"][0]["customValues"]["installation-total"] == 35000
        assert saved["abstractItems"][0]["price"] == 230000
        assert saved["abstractItems"][0]["priceIsManual"] is False

        response = client.post(
            "/api/general/quotation/pdf",
            json=saved,
        )
        assert response.status_code == 200
        assert response.content.startswith(b"%PDF")
        with pdfplumber.open(BytesIO(response.content)) as generated:
            text = "\n".join(page.extract_text() or "" for page in generated.pages)
        normalized_text = " ".join(text.split())
        assert normalized_text.count("Supply") >= 2
        assert normalized_text.count("Installation") >= 2
        assert normalized_text.count("Unit") >= 2
        assert normalized_text.count("Total") >= 2
        assert "1,95,000.00" in text
        assert "35,000.00" in text
        assert "2,30,000.00" in text
        assert "PART A Subtotal" in text
        assert "Subtotal 2,30,000.00" in text
        assert "Grand Total 2,30,000.00" in text

        gst_data = {**saved, "gstEnabled": True}
        gst_response = client.post(
            "/api/general/quotation/pdf",
            json=gst_data,
        )
        assert gst_response.status_code == 200
        with pdfplumber.open(BytesIO(gst_response.content)) as generated:
            gst_text = "\n".join(page.extract_text() or "" for page in generated.pages)
        assert "41,400.00" in gst_text
        assert "2,71,400.00" in gst_text
    engine.dispose()


def test_abstract_totals_follow_each_part_and_match_boq_pdf_totals():
    supply = _cost_pair("Supply")
    installation = _cost_pair("Installation")
    parts = [
        ("part-a", "Part A", 195000, 35000),
        ("part-b", "Part B", 100000, 50000),
        ("part-c", "Part C", 50000, 25000),
    ]
    data = QuotationData.model_validate({
        "includeRateInAmount": False,
        "gstEnabled": True,
        "columns": [
            {"id": "description", "label": "Description", "kind": "description"},
            {"id": "quantity", "label": "Qty", "kind": "quantity"},
            *supply,
            *installation,
            {"id": "amount", "label": "Amount", "kind": "amount"},
        ],
        "abstractItems": [
            {"id": part_id, "description": label, "price": 0}
            for part_id, label, _, _ in parts
        ],
        "products": [
            {
                "id": f"product-{part_id}",
                "abstractItemId": part_id,
                "description": f"Equipment for {label}",
                "quantity": 1,
                "unitPrice": 0,
                "gstRate": 18,
                "customValues": {
                    "supply-unit": supply_cost,
                    "installation-unit": installation_cost,
                },
            }
            for part_id, label, supply_cost, installation_cost in parts
        ],
    })

    assert [item.price for item in data.abstractItems] == [230000, 150000, 75000]
    assert all(item.priceIsManual is False for item in data.abstractItems)
    totals = calculate_totals(
        data.products,
        data.columns,
        data.includeRateInAmount,
    )
    assert totals["subtotal"] == 455000
    assert totals["gst_total"] == 81900
    assert totals["grand_total"] == 536900

    pdf, _ = build_pdf(data)
    with pdfplumber.open(BytesIO(pdf)) as generated:
        text = "\n".join(page.extract_text() or "" for page in generated.pages)
    for amount in (
        "2,30,000.00",
        "1,50,000.00",
        "75,000.00",
        "4,55,000.00",
        "81,900.00",
        "5,36,900.00",
    ):
        assert amount in text


def test_abstract_totals_follow_standard_rate_and_keep_manual_overrides():
    quotation = QuotationData.model_validate({
        "columns": [
            {"id": "quantity", "label": "Qty", "kind": "quantity"},
            {"id": "unitPrice", "label": "Rate", "kind": "unitPrice"},
            {"id": "amount", "label": "Amount", "kind": "amount"},
        ],
        "abstractItems": [{"id": "part-a", "description": "Part A", "price": 0}],
        "products": [{
            "id": "product-a",
            "abstractItemId": "part-a",
            "quantity": 2,
            "unitPrice": 100,
        }],
    })
    assert quotation.abstractItems[0].price == 200
    assert quotation.abstractItems[0].priceIsManual is False

    quotation.products[0].amount = 75
    recalculated = QuotationData.model_validate(
        quotation.model_dump(mode="json")
    )
    assert recalculated.abstractItems[0].price == 75

    manual = QuotationData.model_validate({
        "abstractItems": [{
            "id": "part-a",
            "description": "Part A",
            "price": 125,
            "priceIsManual": True,
        }],
        "products": [{
            "id": "product-a",
            "abstractItemId": "part-a",
            "quantity": 2,
            "unitPrice": 100,
        }],
    })
    assert manual.abstractItems[0].price == 125
    assert manual.abstractItems[0].priceIsManual is True


def test_legacy_text_cost_pairs_are_calculated_for_pdf_without_mutating_saved_columns():
    legacy_columns = [
        {"id": "description", "label": "Description", "kind": "description"},
        {"id": "quantity", "label": "Qty", "kind": "quantity"},
        {"id": "supply-unit", "label": "Supply Unit Cost", "kind": "customText"},
        {"id": "supply-total", "label": "Supply Total Cost", "kind": "customText"},
        {"id": "installation-unit", "label": "Installation Unit Cost", "kind": "customText"},
        {"id": "installation-total", "label": "Installation Total Cost", "kind": "customText"},
        {"id": "amount", "label": "Amount", "kind": "amount"},
    ]
    data = QuotationData.model_validate({
        "columns": legacy_columns,
        "includeRateInAmount": True,
        "abstractItems": [{"id": "part-a", "description": "Part A", "price": 0}],
        "products": [{
            "id": "legacy-item",
            "abstractItemId": "part-a",
            "description": "Equipment",
            "quantity": 2,
            "unitPrice": 0,
            "customValues": {
                "supply-unit": "195000",
                "installation-unit": "35000",
            },
        }],
    })

    pdf, _ = build_pdf(data)
    with pdfplumber.open(BytesIO(pdf)) as generated:
        text = " ".join(
            " ".join((page.extract_text() or "").split())
            for page in generated.pages
        )
    assert "3,90,000.00" in text
    assert "70,000.00" in text
    assert "4,60,000.00" in text
    assert data.columns[2].calculationType is None
    assert data.columns[3].calculationRole is None
    assert data.products[0].customValues["supply-unit"] == "195000"


def test_dynamic_cost_pdf_uses_derived_totals_and_indian_currency():
    supply = _cost_pair("Supply")
    installation = _cost_pair("Installation")
    transportation = _cost_pair("Transportation")
    testing = _cost_pair("Testing")
    data = QuotationData.model_validate({
        "includeRateInAmount": False,
        "boqHeading": "Products BOQ",
        "columns": [
            {"id": "description", "label": "Description", "kind": "description"},
            {"id": "quantity", "label": "Qty", "kind": "quantity"},
            *supply,
            *installation,
            *transportation,
            *testing,
            {"id": "amount", "label": "Amount", "kind": "amount"},
        ],
        "abstractItems": [
            {"id": "part-a", "description": "Panel", "price": 0},
        ],
        "products": [{
            "id": "dynamic-product",
            "abstractItemId": "part-a",
            "description": "Equipment",
            "quantity": 5,
            "unitPrice": 900000,
            "customValues": {
                "supply-unit": 695000,
                "supply-total": 0,
                "installation-unit": 35000,
                "installation-total": 0,
                "transportation-unit": 5000,
                "testing-unit": 2000,
            },
        }],
    })
    pdf, _ = build_pdf(data)
    with pdfplumber.open(BytesIO(pdf)) as generated:
        text = "\n".join(page.extract_text() or "" for page in generated.pages)
    assert "Transportation" in text
    assert "Testing" in text
    assert "Unit" in text
    assert "Total" in text
    assert "34,75,000.00" in text
    assert "1,75,000.00" in text
    assert "25,000.00" in text
    assert "10,000.00" in text
    assert "36,85,000.00" in text


def test_unassigned_legacy_product_uses_first_parts_calculation_columns(tmp_path):
    supply = _cost_pair("Supply")
    installation = _cost_pair("Installation")
    part_columns = [
        {"id": "description", "label": "Description", "kind": "description"},
        {"id": "quantity", "label": "Qty", "kind": "quantity"},
        *supply,
        *installation,
        {"id": "amount", "label": "Amount", "kind": "amount"},
    ]
    data = QuotationData.model_validate({
        "includeRateInAmount": True,
        "partIncludeRateInAmount": {"part-a": False},
        "columns": [
            {"id": "description", "label": "Description", "kind": "description"},
            {"id": "quantity", "label": "Qty", "kind": "quantity"},
            {"id": "amount", "label": "Amount", "kind": "amount"},
        ],
        "partColumns": {"part-a": part_columns},
        "abstractItems": [{"id": "part-a", "description": "Part A", "price": 0}],
        "products": [{
            "id": "legacy-row",
            "description": "Equipment",
            "quantity": 1,
            "unitPrice": 0,
            "customValues": {
                "supply-unit": "1,95,000",
                "installation-unit": "35,000",
            },
        }],
    })
    product = data.products[0]
    assert product.abstractItemId == ""
    assert product.customValues["supply-total"] == 195000
    assert product.customValues["installation-total"] == 35000

    engine, app = make_test_app(tmp_path / "part-fallback.sqlite3")
    with TestClient(app) as client:
        response = client.post(
            "/api/general/quotation/pdf",
            json=data.model_dump(mode="json"),
        )
        assert response.status_code == 200
        assert response.content.startswith(b"%PDF")
        with pdfplumber.open(BytesIO(response.content)) as generated:
            text = "\n".join(page.extract_text() or "" for page in generated.pages)
        assert "1,95,000.00" in text
        assert "35,000.00" in text
        assert "2,30,000.00" in text
        assert "PART A Subtotal 2,30,000.00" in text
    engine.dispose()
