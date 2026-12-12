from __future__ import annotations

from copy import deepcopy
from datetime import date, datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.modules.users.models import User

from .defaults import DEFAULT_SETTINGS
from .models import (
    PurchaseOrder,
    PurchaseOrderAsset,
    PurchaseOrderCompanySettings,
    PurchaseOrderItem,
    PurchaseOrderSupplier,
)
from .schemas import (
    CompanySettings,
    PurchaseOrderDocument,
    PurchaseOrderResponse,
    PurchaseOrderSummary,
    SupplierInput,
    SupplierResponse,
)


CENT = Decimal("0.01")


def is_admin(user: User) -> bool:
    return (user.role or "").strip().lower() in {"admin", "super_admin"}


def require_admin(user: User) -> None:
    if not is_admin(user):
        raise HTTPException(status_code=403, detail="Administrator access is required.")


def money(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def calculate_material(item) -> tuple[Decimal, Decimal]:
    calculated = money(Decimal(item.quantity) * Decimal(item.unitRate))
    effective = (
        money(Decimal(item.manualAmountOverride))
        if item.manualAmountOverride is not None
        else calculated
    )
    return calculated, effective


def calculate_total(document: PurchaseOrderDocument) -> Decimal:
    return money(
        sum(
            (calculate_material(item)[1] for item in document.materials),
            Decimal("0.00"),
        )
    )


def validate_for_status(document: PurchaseOrderDocument, status: str) -> None:
    if status == "DRAFT":
        return
    if not document.purchaseOrderNumber.strip():
        raise HTTPException(status_code=422, detail="Purchase Order number is required.")
    if not document.supplier.companyName.strip():
        raise HTTPException(status_code=422, detail="Supplier company name is required.")
    if not any(item.description.strip() for item in document.materials):
        raise HTTPException(
            status_code=422, detail="At least one material description is required."
        )
    if not document.projectTermsReviewed:
        raise HTTPException(
            status_code=422,
            detail="Confirm that project-specific contractual terms were reviewed.",
        )


def _base_order_statement(user: User):
    statement = select(PurchaseOrder)
    if not is_admin(user):
        statement = statement.where(PurchaseOrder.created_by == user.clerk_user_id)
    return statement


def get_order(db: Session, order_id: int, user: User) -> PurchaseOrder:
    order = db.scalar(
        _base_order_statement(user).where(PurchaseOrder.id == order_id)
    )
    if order is None:
        raise HTTPException(status_code=404, detail="Purchase Order not found.")
    return order


def summarize(order: PurchaseOrder) -> PurchaseOrderSummary:
    return PurchaseOrderSummary(
        id=order.id,
        purchaseOrderNumber=order.purchase_order_number,
        purchaseOrderDate=order.purchase_order_date,
        supplierName=order.supplier_name,
        subject=order.subject,
        totalAmount=order.total_amount,
        status=order.status,
        createdBy=order.created_by_name or order.created_by,
        createdAt=order.created_at,
        updatedAt=order.updated_at,
    )


def serialize(order: PurchaseOrder) -> PurchaseOrderResponse:
    return PurchaseOrderResponse(
        **summarize(order).model_dump(),
        document=PurchaseOrderDocument.model_validate(order.document_snapshot),
    )


def _supplier_dict(supplier: PurchaseOrderSupplier) -> dict:
    return {
        "companyName": supplier.company_name,
        "contactPerson": supplier.contact_person,
        "gstin": supplier.gstin,
        "address": supplier.address,
        "city": supplier.city,
        "state": supplier.state,
        "postalCode": supplier.postal_code,
        "country": supplier.country,
        "email": supplier.email,
        "phone": supplier.phone,
        "notes": supplier.notes,
    }


def _check_company_assets(db: Session, company) -> None:
    assets = (
        ("logo", company.logoAssetId),
        ("seal", company.sealAssetId),
        ("signature", company.signatureAssetId),
    )
    for purpose, asset_id in assets:
        if asset_id is None:
            continue
        asset = db.get(PurchaseOrderAsset, asset_id)
        if asset is None or asset.purpose != purpose:
            raise HTTPException(
                status_code=422,
                detail=f"The configured {purpose} image is unavailable.",
            )


def _check_document_assets(db: Session, document: PurchaseOrderDocument) -> None:
    _check_company_assets(db, document.company)


def _order_values(
    document: PurchaseOrderDocument,
    status: str,
    creator: User,
    total: Decimal,
    supplier_id: int | None,
) -> dict:
    return {
        "purchase_order_number": document.purchaseOrderNumber.strip(),
        "purchase_order_date": document.purchaseOrderDate,
        "status": status,
        "subject": document.subject.strip(),
        "supplier_name": document.supplier.companyName.strip(),
        "supplier_id": supplier_id,
        "created_by": creator.clerk_user_id,
        "created_by_name": creator.full_name,
        "total_amount": total,
        "document_snapshot": document.model_dump(mode="json"),
        "company_snapshot": document.company.model_dump(mode="json"),
        "supplier_snapshot": document.supplier.model_dump(mode="json"),
        "updated_at": datetime.now(timezone.utc),
    }


def _replace_items(order: PurchaseOrder, document: PurchaseOrderDocument) -> None:
    order.items.clear()
    for position, item in enumerate(document.materials):
        calculated, effective = calculate_material(item)
        order.items.append(
            PurchaseOrderItem(
                position=position,
                description=item.description,
                unit=item.unit,
                quantity=item.quantity,
                unit_rate=item.unitRate,
                calculated_amount=calculated,
                manual_amount_override=item.manualAmountOverride,
                effective_amount=effective,
            )
        )


def create_order(
    db: Session,
    document: PurchaseOrderDocument,
    status: str,
    user: User,
) -> PurchaseOrder:
    if not document.purchaseOrderNumber.strip():
        document = document.model_copy(
            update={"purchaseOrderNumber": f"DRAFT-{uuid4().hex[:12].upper()}"}
        )
    validate_for_status(document, status)
    _check_document_assets(db, document)

    supplier_id = document.supplierId
    if supplier_id is not None:
        supplier = get_supplier(db, supplier_id, user, require_active=True)
        document = document.model_copy(
            update={"supplier": SupplierInput.model_validate(_supplier_dict(supplier))}
        )

    if not is_admin(user):
        document = document.model_copy(
            update={
                "company": document.company.model_copy(
                    update={"includeSeal": False, "includeSignature": False}
                )
            }
        )

    total = calculate_total(document)
    order = PurchaseOrder(
        **_order_values(document, status, user, total, supplier_id)
    )
    _replace_items(order, document)
    db.add(order)
    try:
        db.commit()
        db.refresh(order)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="That Purchase Order number is already in use.",
        ) from exc
    except SQLAlchemyError:
        db.rollback()
        raise
    return order


def update_order(
    db: Session,
    order_id: int,
    document: PurchaseOrderDocument,
    status: str,
    user: User,
) -> PurchaseOrder:
    order = get_order(db, order_id, user)
    if not document.purchaseOrderNumber.strip():
        document = document.model_copy(
            update={"purchaseOrderNumber": f"DRAFT-{uuid4().hex[:12].upper()}"}
        )
    validate_for_status(document, status)
    _check_document_assets(db, document)

    supplier_id = document.supplierId
    if supplier_id is not None:
        supplier = get_supplier(db, supplier_id, user, require_active=True)
        document = document.model_copy(
            update={"supplier": SupplierInput.model_validate(_supplier_dict(supplier))}
        )

    if not is_admin(user):
        document = document.model_copy(
            update={
                "company": document.company.model_copy(
                    update={"includeSeal": False, "includeSignature": False}
                )
            }
        )

    total = calculate_total(document)
    for key, value in _order_values(document, status, user, total, supplier_id).items():
        if key not in {"created_by", "created_by_name"}:
            setattr(order, key, value)
    _replace_items(order, document)
    try:
        db.commit()
        db.refresh(order)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="That Purchase Order number is already in use.",
        ) from exc
    except SQLAlchemyError:
        db.rollback()
        raise
    return order


def delete_order(db: Session, order_id: int, user: User) -> None:
    order = get_order(db, order_id, user)
    db.delete(order)
    db.commit()


def duplicate_order(db: Session, order_id: int, user: User) -> PurchaseOrder:
    source = get_order(db, order_id, user)
    document = PurchaseOrderDocument.model_validate(source.document_snapshot)
    document = document.model_copy(
        update={
            "purchaseOrderNumber": (
                f"{source.purchase_order_number[:85]}-COPY-{uuid4().hex[:8].upper()}"
            ),
            "projectTermsReviewed": False,
        }
    )
    return create_order(db, document, "DRAFT", user)


def list_orders(
    db: Session,
    user: User,
    *,
    search: str = "",
    status: str | None = None,
    from_date: date | None = None,
    to_date: date | None = None,
    page: int = 1,
    page_size: int = 25,
) -> tuple[list[PurchaseOrder], int]:
    statement = _base_order_statement(user)
    count_statement = select(func.count()).select_from(PurchaseOrder)
    if not is_admin(user):
        count_statement = count_statement.where(
            PurchaseOrder.created_by == user.clerk_user_id
        )
    if status:
        statement = statement.where(PurchaseOrder.status == status)
        count_statement = count_statement.where(PurchaseOrder.status == status)
    if from_date:
        statement = statement.where(PurchaseOrder.purchase_order_date >= from_date)
        count_statement = count_statement.where(
            PurchaseOrder.purchase_order_date >= from_date
        )
    if to_date:
        statement = statement.where(PurchaseOrder.purchase_order_date <= to_date)
        count_statement = count_statement.where(
            PurchaseOrder.purchase_order_date <= to_date
        )
    query = search.strip()
    if query:
        pattern = f"%{query}%"
        criteria = or_(
            PurchaseOrder.purchase_order_number.ilike(pattern),
            PurchaseOrder.supplier_name.ilike(pattern),
            PurchaseOrder.subject.ilike(pattern),
        )
        statement = statement.where(criteria)
        count_statement = count_statement.where(criteria)

    total = db.scalar(count_statement) or 0
    orders = db.scalars(
        statement.order_by(
            PurchaseOrder.updated_at.desc(), PurchaseOrder.id.desc()
        )
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return list(orders), total


def dashboard(db: Session, user: User) -> dict:
    statement = _base_order_statement(user)
    orders = db.scalars(
        statement.order_by(PurchaseOrder.updated_at.desc()).limit(10)
    ).all()
    counts_statement = select(PurchaseOrder.status, func.count()).group_by(
        PurchaseOrder.status
    )
    value_statement = select(func.coalesce(func.sum(PurchaseOrder.total_amount), 0)).where(
        PurchaseOrder.status.in_(("ISSUED", "COMPLETED"))
    )
    if not is_admin(user):
        counts_statement = counts_statement.where(
            PurchaseOrder.created_by == user.clerk_user_id
        )
        value_statement = value_statement.where(
            PurchaseOrder.created_by == user.clerk_user_id
        )
    counts = dict(db.execute(counts_statement).all())
    return {
        "total": sum(counts.values()),
        "drafts": counts.get("DRAFT", 0),
        "completed": counts.get("COMPLETED", 0),
        "purchaseValue": money(Decimal(str(db.scalar(value_statement) or 0))),
        "recent": [summarize(order) for order in orders],
    }


def get_settings(db: Session, user: User) -> dict:
    record = db.get(PurchaseOrderCompanySettings, 1)
    if record is None:
        record = PurchaseOrderCompanySettings(
            id=1,
            payload=deepcopy(DEFAULT_SETTINGS),
            updated_by=user.clerk_user_id,
        )
        db.add(record)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            record = db.get(PurchaseOrderCompanySettings, 1)
            if record is None:
                raise
        else:
            db.refresh(record)
    return deepcopy(record.payload)


def save_settings(
    db: Session, payload: CompanySettings, user: User
) -> dict:
    require_admin(user)
    _check_company_assets(db, payload.company)
    data = payload.model_dump(mode="json")
    record = db.get(PurchaseOrderCompanySettings, 1)
    if record is None:
        record = PurchaseOrderCompanySettings(id=1, payload=data, updated_by=user.clerk_user_id)
        db.add(record)
    else:
        record.payload = data
        record.updated_by = user.clerk_user_id
        record.updated_at = datetime.now(timezone.utc)
    db.commit()
    return data


def restore_settings(db: Session, user: User) -> dict:
    require_admin(user)
    payload = deepcopy(DEFAULT_SETTINGS)
    record = db.get(PurchaseOrderCompanySettings, 1)
    if record is None:
        record = PurchaseOrderCompanySettings(
            id=1, payload=payload, updated_by=user.clerk_user_id
        )
        db.add(record)
    else:
        record.payload = payload
        record.updated_by = user.clerk_user_id
        record.updated_at = datetime.now(timezone.utc)
    db.commit()
    return payload


def get_supplier(
    db: Session,
    supplier_id: int,
    user: User,
    *,
    require_active: bool = False,
) -> PurchaseOrderSupplier:
    statement = select(PurchaseOrderSupplier).where(
        PurchaseOrderSupplier.id == supplier_id
    )
    if not is_admin(user):
        statement = statement.where(
            PurchaseOrderSupplier.created_by == user.clerk_user_id
        )
    supplier = db.scalar(statement)
    if supplier is None or (require_active and not supplier.is_active):
        raise HTTPException(status_code=404, detail="Supplier not found.")
    return supplier


def supplier_response(supplier: PurchaseOrderSupplier) -> SupplierResponse:
    return SupplierResponse(
        **_supplier_dict(supplier),
        id=supplier.id,
        isActive=supplier.is_active,
        createdBy=supplier.created_by,
        createdAt=supplier.created_at,
        updatedAt=supplier.updated_at,
    )


def list_suppliers(
    db: Session, user: User, search: str = "", include_inactive: bool = False
) -> list[PurchaseOrderSupplier]:
    statement = select(PurchaseOrderSupplier)
    if not is_admin(user):
        statement = statement.where(
            PurchaseOrderSupplier.created_by == user.clerk_user_id
        )
    if not include_inactive:
        statement = statement.where(PurchaseOrderSupplier.is_active.is_(True))
    query = search.strip()
    if query:
        pattern = f"%{query}%"
        statement = statement.where(
            or_(
                PurchaseOrderSupplier.company_name.ilike(pattern),
                PurchaseOrderSupplier.contact_person.ilike(pattern),
                PurchaseOrderSupplier.gstin.ilike(pattern),
            )
        )
    return list(
        db.scalars(statement.order_by(PurchaseOrderSupplier.company_name)).all()
    )


def create_supplier(
    db: Session, payload: SupplierInput, user: User
) -> PurchaseOrderSupplier:
    supplier = PurchaseOrderSupplier(
        **{
            "company_name": payload.companyName.strip(),
            "contact_person": payload.contactPerson,
            "gstin": payload.gstin,
            "address": payload.address,
            "city": payload.city,
            "state": payload.state,
            "postal_code": payload.postalCode,
            "country": payload.country,
            "email": payload.email,
            "phone": payload.phone,
            "notes": payload.notes,
            "created_by": user.clerk_user_id,
        }
    )
    db.add(supplier)
    db.commit()
    db.refresh(supplier)
    return supplier


def update_supplier(
    db: Session, supplier_id: int, payload: SupplierInput, user: User
) -> PurchaseOrderSupplier:
    supplier = get_supplier(db, supplier_id, user)
    data = payload.model_dump()
    mapping = {
        "companyName": "company_name",
        "contactPerson": "contact_person",
        "postalCode": "postal_code",
    }
    for key, value in data.items():
        setattr(supplier, mapping.get(key, key), value.strip() if isinstance(value, str) else value)
    supplier.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(supplier)
    return supplier


def set_supplier_active(
    db: Session, supplier_id: int, active: bool, user: User
) -> None:
    supplier = get_supplier(db, supplier_id, user)
    supplier.is_active = active
    supplier.updated_at = datetime.now(timezone.utc)
    db.commit()


def delete_supplier(db: Session, supplier_id: int, user: User) -> None:
    supplier = get_supplier(db, supplier_id, user)
    reference = db.scalar(
        select(PurchaseOrder.id)
        .where(PurchaseOrder.supplier_id == supplier_id)
        .limit(1)
    )
    if reference is not None:
        raise HTTPException(
            status_code=409,
            detail="This supplier is referenced by saved Purchase Orders; deactivate it instead.",
        )
    db.delete(supplier)
    db.commit()


def validate_asset_purpose(purpose: str) -> str:
    if purpose not in {"logo", "seal", "signature"}:
        raise HTTPException(status_code=422, detail="Unsupported asset purpose.")
    return purpose


def fetch_asset(db: Session, asset_id: int) -> PurchaseOrderAsset:
    asset = db.get(PurchaseOrderAsset, asset_id)
    if asset is None:
        raise HTTPException(status_code=404, detail="Purchase Order asset not found.")
    return asset

