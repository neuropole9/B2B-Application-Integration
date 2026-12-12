from __future__ import annotations

import base64
import hashlib
import io
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import Response
from PIL import Image, UnidentifiedImageError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import CurrentUser
from app.db.session import get_db
from app.modules.users.models import User

from .defaults import DEFAULT_SETTINGS
from .models import PurchaseOrderAsset, PurchaseOrderSupplier
from .pdf_service import build_purchase_order_pdf, safe_filename
from .schemas import (
    AssetResponse,
    CompanySettings,
    DashboardResponse,
    PurchaseOrderDocument,
    PurchaseOrderListResponse,
    PurchaseOrderResponse,
    PurchaseOrderSaveRequest,
    SupplierInput,
    SupplierListResponse,
    SupplierResponse,
)
from .service import (
    create_order,
    create_supplier,
    dashboard,
    delete_order,
    delete_supplier,
    duplicate_order,
    fetch_asset,
    get_order,
    get_settings,
    is_admin,
    list_orders,
    list_suppliers,
    require_admin,
    restore_settings,
    save_settings,
    serialize,
    set_supplier_active,
    summarize,
    supplier_response,
    update_order,
    update_supplier,
    validate_asset_purpose,
)


router = APIRouter(prefix="/api/purchase-orders", tags=["Purchase Orders"])
MAX_ASSET_BYTES = 5 * 1024 * 1024
ALLOWED_IMAGE_FORMATS = {
    "PNG": "image/png",
    "JPEG": "image/jpeg",
    "WEBP": "image/webp",
}


def active_user(
    clerk_user_id: CurrentUser,
    db: Session = Depends(get_db),
) -> User:
    user = db.scalar(
        select(User).where(User.clerk_user_id == clerk_user_id)
    )
    if user is None or not user.is_active:
        raise HTTPException(status_code=403, detail="Purchase Order access is not enabled.")
    return user


def _validate_pdf_assets(db: Session, document: PurchaseOrderDocument) -> None:
    assets = (
        ("logo", document.company.logoAssetId),
        ("seal", document.company.sealAssetId),
        ("signature", document.company.signatureAssetId),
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


def _asset_bytes(db: Session, asset_id: int | None) -> bytes | None:
    if asset_id is None:
        return None
    asset = db.get(PurchaseOrderAsset, asset_id)
    if asset is None:
        raise HTTPException(status_code=404, detail="Purchase Order asset not found.")
    return asset.content


@router.get("/defaults", response_model=CompanySettings)
def defaults(user: User = Depends(active_user)):
    return DEFAULT_SETTINGS


@router.get("/dashboard", response_model=DashboardResponse)
def dashboard_stats(
    db: Session = Depends(get_db),
    user: User = Depends(active_user),
):
    return dashboard(db, user)


@router.get("/settings", response_model=CompanySettings)
def settings(
    db: Session = Depends(get_db),
    user: User = Depends(active_user),
):
    return get_settings(db, user)


@router.put("/settings", response_model=CompanySettings)
def put_settings(
    payload: CompanySettings,
    db: Session = Depends(get_db),
    user: User = Depends(active_user),
):
    require_admin(user)
    return save_settings(db, payload, user)


@router.post("/settings/restore-defaults", response_model=CompanySettings)
def restore_company_defaults(
    db: Session = Depends(get_db),
    user: User = Depends(active_user),
):
    require_admin(user)
    return restore_settings(db, user)


@router.get("/suppliers", response_model=SupplierListResponse)
def suppliers(
    search: str = Query(default="", max_length=255),
    include_inactive: bool = False,
    db: Session = Depends(get_db),
    user: User = Depends(active_user),
):
    return {
        "items": [
            supplier_response(supplier)
            for supplier in list_suppliers(
                db, user, search, include_inactive=include_inactive
            )
        ]
    }


@router.post("/suppliers", response_model=SupplierResponse, status_code=201)
def add_supplier(
    payload: SupplierInput,
    db: Session = Depends(get_db),
    user: User = Depends(active_user),
):
    supplier = create_supplier(db, payload, user)
    return supplier_response(supplier)


@router.patch("/suppliers/{supplier_id}", response_model=SupplierResponse)
def patch_supplier(
    supplier_id: int,
    payload: SupplierInput,
    db: Session = Depends(get_db),
    user: User = Depends(active_user),
):
    supplier = update_supplier(db, supplier_id, payload, user)
    return supplier_response(supplier)


@router.patch("/suppliers/{supplier_id}/active")
def supplier_active(
    supplier_id: int,
    active: bool = Query(...),
    db: Session = Depends(get_db),
    user: User = Depends(active_user),
):
    set_supplier_active(db, supplier_id, active, user)
    return {"success": True}


@router.delete("/suppliers/{supplier_id}")
def remove_supplier(
    supplier_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(active_user),
):
    delete_supplier(db, supplier_id, user)
    return {"success": True}


@router.post("/assets", response_model=AssetResponse, status_code=201)
async def upload_company_asset(
    purpose: Literal["logo", "seal", "signature"] = Query(...),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(active_user),
):
    require_admin(user)
    validate_asset_purpose(purpose)
    content = await file.read(MAX_ASSET_BYTES + 1)
    if not content or len(content) > MAX_ASSET_BYTES:
        raise HTTPException(status_code=413, detail="Image must be 5 MB or smaller.")
    try:
        image = Image.open(io.BytesIO(content))
        image_format = image.format
        image.verify()
        width, height = Image.open(io.BytesIO(content)).size
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise HTTPException(status_code=415, detail="Upload a valid PNG, JPEG, or WEBP image.") from exc
    if image_format not in ALLOWED_IMAGE_FORMATS:
        raise HTTPException(status_code=415, detail="Upload a valid PNG, JPEG, or WEBP image.")
    if width > 5000 or height > 5000:
        raise HTTPException(status_code=413, detail="Image dimensions must not exceed 5000 by 5000 pixels.")

    content_type = ALLOWED_IMAGE_FORMATS[image_format]
    asset = PurchaseOrderAsset(
        purpose=purpose,
        content_type=content_type,
        filename=f"po-{purpose}-{hashlib.sha256(content).hexdigest()[:16]}.{image_format.lower()}",
        sha256=hashlib.sha256(content).hexdigest(),
        content=content,
        uploaded_by=user.clerk_user_id,
    )
    db.add(asset)
    db.commit()
    db.refresh(asset)
    data_url = f"data:{content_type};base64,{base64.b64encode(content).decode('ascii')}"
    return AssetResponse(
        id=asset.id,
        purpose=asset.purpose,
        contentType=asset.content_type,
        dataUrl=data_url,
    )


@router.get("/assets/{asset_id}")
def get_company_asset(
    asset_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(active_user),
):
    asset = fetch_asset(db, asset_id)
    if asset.purpose in {"seal", "signature"} and not is_admin(user):
        raise HTTPException(status_code=403, detail="Administrator access is required for this image.")
    return Response(
        content=asset.content,
        media_type=asset.content_type,
        headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"},
    )


@router.get("", response_model=PurchaseOrderListResponse)
def get_orders(
    search: str = Query(default="", max_length=255),
    status: Literal["DRAFT", "ISSUED", "COMPLETED"] | None = None,
    from_date: date | None = None,
    to_date: date | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    db: Session = Depends(get_db),
    user: User = Depends(active_user),
):
    orders, total = list_orders(
        db,
        user,
        search=search,
        status=status,
        from_date=from_date,
        to_date=to_date,
        page=page,
        page_size=page_size,
    )
    return {
        "items": [summarize(order).model_dump() for order in orders],
        "total": total,
        "page": page,
        "pageSize": page_size,
    }


@router.post("", response_model=PurchaseOrderResponse, status_code=201)
def save_order(
    payload: PurchaseOrderSaveRequest,
    db: Session = Depends(get_db),
    user: User = Depends(active_user),
):
    order = create_order(db, payload.document, payload.status, user)
    return serialize(order)


@router.post("/preview")
def preview_pdf(
    payload: PurchaseOrderDocument,
    db: Session = Depends(get_db),
    user: User = Depends(active_user),
):
    document = payload
    if not is_admin(user):
        document = document.model_copy(
            update={
                "company": document.company.model_copy(
                    update={"includeSeal": False, "includeSignature": False}
                )
            }
        )
    _validate_pdf_assets(db, document)
    pdf, filename = build_purchase_order_pdf(
        document,
        lambda asset_id: _asset_bytes(db, asset_id),
    )
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'inline; filename="{safe_filename(filename)}"',
            "Cache-Control": "private, no-store",
        },
    )


@router.get("/{order_id}/pdf")
def download_pdf(
    order_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(active_user),
):
    order = get_order(db, order_id, user)
    document = PurchaseOrderDocument.model_validate(order.document_snapshot)
    if not is_admin(user):
        document = document.model_copy(
            update={
                "company": document.company.model_copy(
                    update={"includeSeal": False, "includeSignature": False}
                )
            }
        )
    _validate_pdf_assets(db, document)
    pdf, filename = build_purchase_order_pdf(
        document,
        lambda asset_id: _asset_bytes(db, asset_id),
    )
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{safe_filename(filename)}"',
            "Cache-Control": "private, no-store",
        },
    )


@router.post("/{order_id}/duplicate", response_model=PurchaseOrderResponse, status_code=201)
def copy_order(
    order_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(active_user),
):
    return serialize(duplicate_order(db, order_id, user))


@router.get("/{order_id}", response_model=PurchaseOrderResponse)
def order_detail(
    order_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(active_user),
):
    return serialize(get_order(db, order_id, user))


@router.patch("/{order_id}", response_model=PurchaseOrderResponse)
def update_existing_order(
    order_id: int,
    payload: PurchaseOrderSaveRequest,
    db: Session = Depends(get_db),
    user: User = Depends(active_user),
):
    order = update_order(db, order_id, payload.document, payload.status, user)
    return serialize(order)


@router.delete("/{order_id}", status_code=204)
def remove_order(
    order_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(active_user),
):
    delete_order(db, order_id, user)

