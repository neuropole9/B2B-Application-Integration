
from datetime import datetime, time, timezone
from decimal import Decimal, ROUND_HALF_UP
from pathlib import PurePosixPath

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.modules.lighting_quotation.models import (
    LightingQuotation,
)
from app.modules.lighting_quotation.schemas import (
    LightingQuotationPayload,
)


# ============================================================
# CONSTANTS
# ============================================================

MONEY = Decimal("0.01")
GST_RATE = Decimal("18")
MAX_AMOUNT = Decimal("999999999999.99")


# ============================================================
# UTILITIES
# ============================================================

def round_money(value):
    return Decimal(str(value)).quantize(
        MONEY,
        rounding=ROUND_HALF_UP,
    )


def now_utc():
    return datetime.now(timezone.utc)


def is_admin(user):
    return user.role in ("admin", "super_admin")


def validate_image_reference(value):
    """
    Saved quotations must reference images stored on
    the server.

    Temporary base64 images may be used by the existing
    PDF preview route but cannot be persisted as image
    references.
    """
    if value is None:
        return

    if (
        not isinstance(value, str)
        or not value.startswith("lighting/")
        or "\\" in value
        or "?" in value
        or "#" in value
    ):
        raise HTTPException(
            status_code=422,
            detail=(
                "Upload images through the Lighting image API "
                "before saving the quotation."
            ),
        )

    parts = PurePosixPath(value).parts

    if (
        len(parts) < 3
        or any(
            part in ("", ".", "..")
            for part in value.split("/")
        )
    ):
        raise HTTPException(
            status_code=422,
            detail="Invalid Lighting image reference.",
        )


# ============================================================
# TERMS & CONDITIONS HELPERS
# ============================================================

def normalize_lighting_terms(terms):
    """
    Supports:
    - Legacy string-based terms
    - New LightingTerm Pydantic objects
    - Structured dictionaries from stored JSON

    Preserve all terms, including unselected terms.
    """

    if terms is None:
        return []

    normalized = []
    seen_ids = set()

    for index, term in enumerate(terms):
        if isinstance(term, str):
            term_id = f"legacy_{index + 1}"
            text = term.strip()
            selected = True
            order = index

        elif isinstance(term, dict):
            term_id = term.get(
                "id",
                f"legacy_{index + 1}",
            )
            text = term.get("text", "")
            selected = term.get("selected", True)
            order = term.get("order", index)

        else:
            # Pydantic LightingTerm object
            term_id = term.id
            text = term.text
            selected = term.selected
            order = term.order

        if not isinstance(term_id, str):
            raise HTTPException(
                status_code=422,
                detail="Invalid term identifier.",
            )

        term_id = term_id.strip()

        if not term_id or len(term_id) > 100:
            raise HTTPException(
                status_code=422,
                detail="Invalid term identifier.",
            )

        if term_id in seen_ids:
            raise HTTPException(
                status_code=422,
                detail="Duplicate Terms & Conditions ID.",
            )

        seen_ids.add(term_id)

        if not isinstance(text, str):
            raise HTTPException(
                status_code=422,
                detail="Term text must be a string.",
            )

        text = text.strip()

        if len(text) > 5000:
            raise HTTPException(
                status_code=422,
                detail="Term text exceeds 5000 characters.",
            )

        if not isinstance(selected, bool):
            raise HTTPException(
                status_code=422,
                detail="Invalid term selection value.",
            )

        if (
            not isinstance(order, int)
            or isinstance(order, bool)
            or order < 0
        ):
            raise HTTPException(
                status_code=422,
                detail="Invalid Terms & Conditions order.",
            )

        if selected and not text:
            raise HTTPException(
                status_code=422,
                detail=(
                    "Selected Terms & Conditions "
                    "cannot be empty."
                ),
            )

        normalized.append({
            "id": term_id,
            "text": text,
            "selected": selected,
            "order": order,
        })

    if len(normalized) > 100:
        raise HTTPException(
            status_code=422,
            detail="Maximum 100 terms are allowed.",
        )

    normalized.sort(
        key=lambda item: item["order"]
    )

    # Normalize order into consecutive integers.
    for index, term in enumerate(normalized):
        term["order"] = index

    return normalized


# ============================================================
# QUOTATION VALIDATION AND CALCULATION
# ============================================================

def prepare_quotation(payload: LightingQuotationPayload):
    """
    Validate and normalize Lighting quotation data.

    Draft:
        - Customer and quotation number are required.
        - Products may be incomplete or absent.
        - Existing BOQ configuration is preserved.

    Pending / Completed:
        - Product information must be complete.
        - At least one product is required.
        - Calculations are validated.

    Monetary totals are calculated by the backend.

    Terms:
        - Structured terms are preserved.
        - Unselected terms remain in saved data.
        - Legacy string terms are supported.
    """

    data = payload.model_dump(mode="json")

    number = payload.quotation_number.strip()
    customer_name = payload.customer.name.strip()

    is_draft = payload.status == "Draft"

    # --------------------------------------------------------
    # COMMON REQUIRED INFORMATION
    # --------------------------------------------------------

    if not number:
        raise HTTPException(
            status_code=422,
            detail="Quotation number is required.",
        )

    if not customer_name:
        raise HTTPException(
            status_code=422,
            detail="Customer name is required.",
        )

    data["quotation_number"] = number

    # --------------------------------------------------------
    # FIXED COVER / SIGNATURE IMAGE REFERENCES
    # --------------------------------------------------------

    for field in (
        "cover_image",
        "closing_image",
        "signature_image",
    ):
        validate_image_reference(
            getattr(payload, field)
        )

    # --------------------------------------------------------
    # BOQ CONFIGURATION
    # --------------------------------------------------------

    columns = payload.commercial.boq_columns

    custom_ids = {
        column.id
        for column in columns
        if column.field == "custom"
    }

    # --------------------------------------------------------
    # PRODUCT VALIDATION
    # --------------------------------------------------------

    if not is_draft and not payload.products:
        raise HTTPException(
            status_code=422,
            detail=(
                "Add at least one Lighting product "
                "before finalizing the quotation."
            ),
        )

    seen_ids = set()
    ordered_products = []

    subtotal = Decimal("0.00")

    for index, product in enumerate(payload.products):

        if product.id in seen_ids:
            raise HTTPException(
                status_code=422,
                detail="Duplicate Lighting product ID.",
            )

        seen_ids.add(product.id)

        if not is_draft:
            if not product.model_number.strip():
                raise HTTPException(
                    status_code=422,
                    detail=(
                        "Every product requires "
                        "a model number."
                    ),
                )

            if not product.product_name.strip():
                raise HTTPException(
                    status_code=422,
                    detail=(
                        "Every product requires "
                        "a product name."
                    ),
                )

        # ----------------------------------------------------
        # SPECIFICATIONS
        # ----------------------------------------------------

        specification_ids = [
            spec.id
            for spec in product.specifications
        ]

        if len(specification_ids) != len(
            set(specification_ids)
        ):
            raise HTTPException(
                status_code=422,
                detail=(
                    "Duplicate specification ID "
                    "in a product."
                ),
            )

        for spec in product.specifications:
            if (
                not is_draft
                and not spec.heading.strip()
            ):
                raise HTTPException(
                    status_code=422,
                    detail=(
                        "Specification headings "
                        "cannot be empty."
                    ),
                )

        # ----------------------------------------------------
        # PRODUCT IMAGES
        # ----------------------------------------------------

        validate_image_reference(
            product.image_1
        )

        validate_image_reference(
            product.image_2
        )

        # ----------------------------------------------------
        # PRODUCT CALCULATION
        # ----------------------------------------------------

        price = round_money(
            product.unit_price
        )

        amount = round_money(
            Decimal(product.quantity) * price
        )

        if amount > MAX_AMOUNT:
            raise HTTPException(
                status_code=422,
                detail=(
                    "Product amount exceeds "
                    "the supported limit."
                ),
            )

        subtotal += amount

        if subtotal > MAX_AMOUNT:
            raise HTTPException(
                status_code=422,
                detail=(
                    "Quotation subtotal exceeds "
                    "the supported limit."
                ),
            )

        # ----------------------------------------------------
        # SERIALIZE PRODUCT
        # ----------------------------------------------------

        item = product.model_dump(
            mode="json"
        )

        item["unit_price"] = float(price)
        item["total"] = float(amount)
        item["display_order"] = index + 1

        item["boq_values"] = {
            key: value.strip()
            for key, value in product.boq_values.items()
            if key in custom_ids
        }

        ordered_products.append(item)

    # --------------------------------------------------------
    # COMMERCIAL CALCULATIONS
    # --------------------------------------------------------

    subtotal = round_money(subtotal)

    requested_discount = round_money(
        payload.commercial.discount_amount
    )

    if requested_discount > subtotal and not is_draft:
        raise HTTPException(
            status_code=422,
            detail=(
                "Discount cannot exceed "
                "quotation subtotal."
            ),
        )

    applied_discount = min(
        requested_discount,
        subtotal,
    )

    taxable = round_money(
        subtotal - applied_discount
    )

    gst_enabled = (
        payload.commercial.gst_enabled
    )

    gst_amount = (
        round_money(
            taxable
            * GST_RATE
            / Decimal("100")
        )
        if gst_enabled
        else Decimal("0.00")
    )

    grand_total = round_money(
        taxable + gst_amount
    )

    if grand_total > MAX_AMOUNT:
        raise HTTPException(
            status_code=422,
            detail=(
                "Grand total exceeds "
                "the supported limit."
            ),
        )

    # --------------------------------------------------------
    # NORMALIZED PRODUCTS AND COMMERCIAL DATA
    # --------------------------------------------------------

    data["products"] = ordered_products

    data["commercial"] = {
        "subtotal": float(subtotal),

        "discount_amount": float(
            requested_discount
            if is_draft
            else applied_discount
        ),

        "gst_enabled": gst_enabled,
        "gst_percent": float(GST_RATE),
        "gst_amount": float(gst_amount),
        "grand_total": float(grand_total),

        "boq_columns": [
            column.model_dump(mode="json")
            for column in columns
        ],
    }

    # --------------------------------------------------------
    # TERMS AND CONDITIONS
    # --------------------------------------------------------

    data["terms_and_conditions"] = (
        normalize_lighting_terms(
            payload.terms_and_conditions
        )
    )

    return data


# ============================================================
# SERIALIZE EXISTING RECORD
# ============================================================

def serialize_quotation(record):
    return {
        "id": record.id,
        "quotation_number": record.quotation_number,
        "quotation_date": (
            record.quotation_date.date().isoformat()
        ),
        "customer": record.customer,
        "products": record.products,
        "cover_image": record.cover_image,
        "closing_image": record.closing_image,
        "commercial": record.commercial,

        "terms_and_conditions": (
            normalize_lighting_terms(
                record.terms_and_conditions
            )
        ),

        "bank_details": record.bank_details,
        "signature_image": record.signature_image,
        "status": record.status,
        "created_by": record.created_by,
        "created_at": record.created_at.isoformat(),
        "updated_at": record.updated_at.isoformat(),
    }


# ============================================================
# AUTHORIZED RECORD ACCESS
# ============================================================

def get_authorized_quotation(
    db,
    quotation_id,
    user,
):
    record = db.get(
        LightingQuotation,
        quotation_id,
    )

    if record is None:
        raise HTTPException(
            status_code=404,
            detail="Lighting quotation not found.",
        )

    if (
        not is_admin(user)
        and record.created_by != user.clerk_user_id
    ):
        raise HTTPException(
            status_code=404,
            detail="Lighting quotation not found.",
        )

    return record


# ============================================================
# LIST QUOTATIONS
# ============================================================

def list_quotations(db, user):
    query = select(
        LightingQuotation
    )

    if not is_admin(user):
        query = query.where(
            LightingQuotation.created_by
            == user.clerk_user_id
        )

    query = query.order_by(
        LightingQuotation.updated_at.desc()
    )

    records = db.execute(
        query
    ).scalars().all()

    return [
        serialize_quotation(record)
        for record in records
    ]


# ============================================================
# CREATE QUOTATION
# ============================================================

def create_quotation(
    db,
    payload,
    user,
):
    data = prepare_quotation(
        payload
    )

    timestamp = now_utc()

    record = LightingQuotation(
        quotation_number=data["quotation_number"],

        quotation_date=datetime.combine(
            payload.quotation_date,
            time.min,
            tzinfo=timezone.utc,
        ),

        customer=data["customer"],
        products=data["products"],
        cover_image=data["cover_image"],
        closing_image=data["closing_image"],
        commercial=data["commercial"],

        terms_and_conditions=(
            data["terms_and_conditions"]
        ),

        bank_details=data["bank_details"],
        signature_image=data["signature_image"],
        status=data["status"],

        created_by=user.clerk_user_id,
        created_at=timestamp,
        updated_at=timestamp,
    )

    try:
        db.add(record)
        db.commit()
        db.refresh(record)

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=409,
            detail=(
                "Lighting quotation number "
                "already exists."
            ),
        )

    return serialize_quotation(
        record
    )


# ============================================================
# UPDATE QUOTATION
# ============================================================

def update_quotation(
    db,
    quotation_id,
    payload,
    user,
):
    record = get_authorized_quotation(
        db,
        quotation_id,
        user,
    )

    data = prepare_quotation(
        payload
    )

    record.quotation_number = (
        data["quotation_number"]
    )

    record.quotation_date = datetime.combine(
        payload.quotation_date,
        time.min,
        tzinfo=timezone.utc,
    )

    record.customer = data["customer"]
    record.products = data["products"]
    record.cover_image = data["cover_image"]
    record.closing_image = data["closing_image"]
    record.commercial = data["commercial"]

    record.terms_and_conditions = (
        data["terms_and_conditions"]
    )

    record.bank_details = data["bank_details"]
    record.signature_image = data["signature_image"]
    record.status = data["status"]

    record.updated_at = now_utc()

    try:
        db.commit()
        db.refresh(record)

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=409,
            detail=(
                "Lighting quotation number "
                "already exists."
            ),
        )

    return serialize_quotation(
        record
    )


# ============================================================
# DELETE QUOTATION
# ============================================================

def delete_quotation(
    db,
    quotation_id,
    user,
):
    record = get_authorized_quotation(
        db,
        quotation_id,
        user,
    )

    db.delete(record)
    db.commit()
