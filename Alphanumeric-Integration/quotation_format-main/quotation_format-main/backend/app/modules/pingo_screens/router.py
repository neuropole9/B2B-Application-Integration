import base64
import binascii
import hashlib
import logging
import os
import re
import uuid
from datetime import date, datetime, timezone
from io import BytesIO
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import CurrentUser
from app.db.session import get_db
from app.modules.general_quotation.pdf_service import DEFAULT_SIGNATURE_PATH
from app.modules.invoice.signature import (
    MAX_SIGNATURE_BYTES,
    decode_signature_data_url,
)
from app.modules.users.models import User
from .models import (
    PingoAuditEvent,
    PingoCustomer,
    PingoIssuedDocument,
    PingoOrganization,
    PingoQuotation,
)
from .schemas import IssueRequest, IssueResponse, WorkspaceUpdate
from .service import validate_and_calculate

logger = logging.getLogger("uvicorn.error")
_PINGO_SIGNATURE_REFERENCE = re.compile(r"custom:([0-9a-f]{32})\.(png|jpeg)\Z")


def get_pingo_user(
    clerk_user_id: CurrentUser,
    db: Session = Depends(get_db),
) -> User:
    user = db.execute(
        select(User).where(User.clerk_user_id == clerk_user_id)
    ).scalar_one_or_none()
    if user is None or not user.is_active:
        raise HTTPException(status_code=403, detail="Pingo Screens access is not enabled for this account.")
    return user


router = APIRouter(
    prefix="/api/pingo-screens",
    tags=["Pingo Screens"],
    dependencies=[Depends(get_pingo_user)],
)


DEFAULT_COMPANY = {
    "displayName": "Alpha Numeric Innovations",
    "legalName": "Alpha Numeric Innovations Private Limited",
    "address": "320, East Avenue, Fifth Floor, Ayyappa Society Main Rd, near YSR Statue, Madhapur, Hyderabad, Telangana 500081",
    "website": "www.anipjgroup.com",
    "email": "alphanumericinnovations@gmail.com",
    "phone": "",
    "currency": "INR",
    "quotePrefix": "ANI/QTN",
    "nextQuoteNumber": 1,
    "defaultTerms": ["50% advance along with purchase order.", "Balance payment before dispatch."],
    "signatoryName": "Authorized Signatory",
    "signatoryDesignation": "",
    "timezone": "Asia/Kolkata",
}


def _organization(
    db: Session,
    user: User,
    *,
    create: bool,
) -> PingoOrganization | None:
    organization = db.execute(
        select(PingoOrganization).where(
            PingoOrganization.owner_clerk_id == user.clerk_user_id
        )
    ).scalar_one_or_none()
    if organization is not None or not create:
        return organization

    company = dict(DEFAULT_COMPANY)
    organization = PingoOrganization(
        id=uuid.uuid4(),
        owner_clerk_id=user.clerk_user_id,
        name=company["displayName"],
        legal_name=company["legalName"],
        settings={"company": company, "ui": {"hiddenEditorPanels": []}},
    )
    db.add(organization)
    db.commit()
    db.refresh(organization)
    return organization


def _customer_data(customer: PingoCustomer) -> dict[str, Any]:
    return {
        "id": customer.id,
        "companyName": customer.company_name,
        "contactPerson": customer.contact_person,
        "address": customer.address,
        "email": customer.email,
        "phone": customer.phone,
        "gstin": customer.gstin,
        "archived": customer.archived,
        "updatedAt": customer.updated_at.isoformat(),
    }


def _quotation_data(quotation: PingoQuotation) -> dict[str, Any]:
    return {
        **quotation.document,
        "id": quotation.id,
        "status": quotation.status,
        "quoteNumber": quotation.quote_number,
        "revision": quotation.revision,
        "date": quotation.quote_date.isoformat(),
        "customerId": quotation.customer_id or "",
        "equipment": quotation.equipment,
        "columns": quotation.columns,
        "rows": quotation.rows,
        "financialConfig": quotation.financial_config,
        "sections": quotation.sections,
        "technicalSpecs": quotation.technical_specs,
        "productImages": quotation.product_images,
        "version": quotation.version,
        "updatedAt": quotation.updated_at.isoformat(),
        "customerSnapshot": quotation.customer_snapshot,
        "snapshot": quotation.document.get("snapshot"),
        "parentQuoteId": quotation.parent_quote_id,
    }


def _workspace_data(
    db: Session,
    organization: PingoOrganization,
) -> dict[str, Any]:
    customers = db.execute(
        select(PingoCustomer)
        .where(PingoCustomer.organization_id == organization.id)
        .order_by(PingoCustomer.updated_at.desc())
    ).scalars().all()
    quotations = db.execute(
        select(PingoQuotation)
        .where(PingoQuotation.organization_id == organization.id)
        .order_by(PingoQuotation.created_at.desc())
    ).scalars().all()
    settings = organization.settings or {}
    return {
        "schemaVersion": 2,
        "company": settings.get("company", DEFAULT_COMPANY),
        "customers": [_customer_data(customer) for customer in customers],
        "quotations": [_quotation_data(quotation) for quotation in quotations],
        "ui": settings.get("ui", {"hiddenEditorPanels": []}),
    }


def _pingo_signature_directory(user: User) -> Path:
    media_root = os.getenv("MEDIA_ROOT")
    root = (
        Path(media_root)
        if media_root
        else Path(__file__).resolve().parents[3] / "media"
    )
    owner_key = hashlib.sha256(user.clerk_user_id.encode("utf-8")).hexdigest()
    return root / "pingo-signatures" / owner_key


def _pingo_signature_path(user: User, signature_reference: str) -> Path:
    match = _PINGO_SIGNATURE_REFERENCE.fullmatch(signature_reference)
    if match is None:
        raise HTTPException(status_code=404, detail="Pingo Screens signature not found.")
    file_id, extension = match.groups()
    return _pingo_signature_directory(user) / f"{file_id}.{extension}"


def _customer_for_org(
    db: Session,
    organization_id: uuid.UUID,
    customer_id: str | None,
) -> PingoCustomer | None:
    if not customer_id:
        return None
    customer = db.execute(
        select(PingoCustomer).where(
            PingoCustomer.id == customer_id,
            PingoCustomer.organization_id == organization_id,
        )
    ).scalar_one_or_none()
    if customer is None:
        raise HTTPException(status_code=422, detail="Quotation customer is not available in this account.")
    return customer


def _audit(
    db: Session,
    organization_id: uuid.UUID,
    actor_id: str,
    event_type: str,
    target_id: str,
    details: dict[str, Any] | None = None,
) -> None:
    db.add(PingoAuditEvent(
        organization_id=organization_id,
        actor_id=actor_id,
        event_type=event_type,
        target_table="pingo_screens_quotations",
        target_id=target_id,
        details=details or {},
    ))


def _sync_quotation(
    db: Session,
    organization: PingoOrganization,
    actor_id: str,
    data: dict[str, Any],
    existing: PingoQuotation | None,
) -> None:
    quote_id = str(data.get("id") or "")
    quote_number = str(data.get("quoteNumber") or "").strip()
    status = str(data.get("status") or "draft")
    if not quote_id or len(quote_id) > 64 or not quote_number or len(quote_number) > 100:
        raise HTTPException(status_code=422, detail="Quotation id and number are required.")
    if status not in {"draft", "archived", "issued"}:
        raise HTTPException(status_code=422, detail="Invalid quotation status.")
    if status == "issued" and existing is None:
        raise HTTPException(status_code=409, detail="Use the issue endpoint to issue a quotation.")
    if existing is not None and existing.status == "issued":
        return
    if status == "issued":
        raise HTTPException(status_code=409, detail="Issued quotations cannot be changed.")
    revision = data.get("revision", 0)
    version = data.get("version", 1)
    if isinstance(revision, bool) or not isinstance(revision, int) or revision < 0:
        raise HTTPException(status_code=422, detail="Quotation revision must be a non-negative integer.")
    if isinstance(version, bool) or not isinstance(version, int) or version < 1:
        raise HTTPException(status_code=422, detail="Quotation version must be a positive integer.")

    customer_id = str(data.get("customerId") or "") or None
    _customer_for_org(db, organization.id, customer_id)
    parent_quote_id = str(data.get("parentQuoteId") or "") or None
    if parent_quote_id:
        parent = db.execute(
            select(PingoQuotation).where(
                PingoQuotation.id == parent_quote_id,
                PingoQuotation.organization_id == organization.id,
            )
        ).scalar_one_or_none()
        if parent is None:
            raise HTTPException(status_code=422, detail="Parent quotation is not available in this account.")

    try:
        quote_date = date.fromisoformat(str(data.get("date") or ""))
    except ValueError:
        raise HTTPException(status_code=422, detail="Quotation date must be a valid ISO date.") from None

    rows = data.get("rows", [])
    columns = data.get("columns", [])
    if not isinstance(rows, list) or not isinstance(columns, list):
        raise HTTPException(status_code=422, detail="Quotation rows and columns must be arrays.")
    if len(rows) > 10 or len(columns) > 8:
        raise HTTPException(status_code=422, detail="Quotation Abstract cannot exceed 10 rows or 8 columns.")
    if existing is None:
        existing = PingoQuotation(
            id=quote_id,
            organization_id=organization.id,
            created_by=actor_id,
        )
        db.add(existing)
    elif existing.id != quote_id or existing.organization_id != organization.id:
        raise HTTPException(status_code=404, detail="Quotation not found.")

    existing.status = status
    existing.quote_number = quote_number
    existing.revision = revision
    existing.parent_quote_id = parent_quote_id
    existing.customer_id = customer_id
    existing.quote_date = quote_date
    existing.quote_metadata = {
        key: data.get(key)
        for key in (
            "panel",
            "projectType",
            "currency",
            "projectName",
            "siteLocation",
            "subject",
            "validity",
            "referenceNumber",
            "preparedBy",
            "projectSummary",
            "productDescription",
            "closingStatement",
        )
        if key in data
    }
    equipment = data.get("equipment") or {}
    financial_config = data.get("financialConfig") or {}
    sections = data.get("sections") or []
    technical_specs = data.get("technicalSpecs") or []
    product_images = data.get("productImages") or []
    if (
        not isinstance(equipment, dict)
        or not isinstance(financial_config, dict)
        or not all(isinstance(value, list) for value in (sections, technical_specs, product_images))
    ):
        raise HTTPException(status_code=422, detail="Quotation detail sections are invalid.")
    existing.equipment = equipment
    existing.columns = columns
    existing.rows = rows
    existing.financial_config = financial_config
    existing.sections = sections
    existing.technical_specs = technical_specs
    existing.product_images = product_images
    existing.document = data
    existing.version = version


@router.get("/workspace")
def get_workspace(
    user: User = Depends(get_pingo_user),
    db: Session = Depends(get_db),
):
    organization = _organization(db, user, create=True)
    assert organization is not None
    return _workspace_data(db, organization)


@router.post("/signature")
async def upload_signature(
    file: UploadFile = File(...),
    user: User = Depends(get_pingo_user),
):
    if file.content_type not in {"image/png", "image/jpeg"}:
        raise HTTPException(status_code=422, detail="Upload a PNG or JPEG signature image.")
    image_bytes = await file.read(MAX_SIGNATURE_BYTES + 1)
    await file.close()
    if len(image_bytes) > MAX_SIGNATURE_BYTES:
        raise HTTPException(status_code=422, detail="Signature image must be no larger than 2 MB.")

    data_url = (
        f"data:{file.content_type};base64,"
        f"{base64.b64encode(image_bytes).decode('ascii')}"
    )
    try:
        validated_bytes, extension = decode_signature_data_url(data_url)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error

    file_id = uuid.uuid4().hex
    directory = _pingo_signature_directory(user)
    directory.mkdir(parents=True, exist_ok=True)
    signature_path = directory / f"{file_id}.{extension}"
    temporary_path = signature_path.with_suffix(f"{signature_path.suffix}.tmp")
    temporary_path.write_bytes(validated_bytes)
    temporary_path.replace(signature_path)
    return {"signature_id": f"custom:{file_id}.{extension}"}


@router.get("/signature/default")
def default_signature():
    return FileResponse(
        DEFAULT_SIGNATURE_PATH,
        media_type="image/png",
        headers={"Cache-Control": "private, no-store"},
    )


@router.get("/signature/{signature_reference}")
def get_uploaded_signature(
    signature_reference: str,
    user: User = Depends(get_pingo_user),
):
    signature_path = _pingo_signature_path(user, signature_reference)
    if not signature_path.is_file():
        raise HTTPException(status_code=404, detail="Pingo Screens signature not found.")
    media_type = "image/png" if signature_path.suffix == ".png" else "image/jpeg"
    return FileResponse(
        signature_path,
        media_type=media_type,
        headers={"Cache-Control": "private, no-store"},
    )


@router.put("/workspace")
def save_workspace(
    payload: WorkspaceUpdate,
    user: User = Depends(get_pingo_user),
    db: Session = Depends(get_db),
):
    organization = _organization(db, user, create=True)
    assert organization is not None
    company = payload.company
    organization.name = str(company.get("displayName") or "Alpha Numeric Innovations")[:200]
    organization.legal_name = str(company.get("legalName") or organization.name)[:240]
    organization.settings = {
        "company": company,
        "ui": payload.ui,
    }

    for customer_data in payload.customers:
        customer_id = str(customer_data.get("id") or "")
        if not customer_id or len(customer_id) > 64:
            raise HTTPException(status_code=422, detail="Customer id is required.")
        for field in ("companyName", "contactPerson", "address", "email", "phone"):
            if not isinstance(customer_data.get(field, ""), str):
                raise HTTPException(status_code=422, detail=f"Customer {field} must be text.")
        gstin = customer_data.get("gstin")
        if gstin is not None and not isinstance(gstin, str):
            raise HTTPException(status_code=422, detail="Customer GSTIN must be text.")
        if not isinstance(customer_data.get("archived", False), bool):
            raise HTTPException(status_code=422, detail="Customer archived status must be boolean.")
        customer = db.execute(
            select(PingoCustomer).where(PingoCustomer.id == customer_id)
        ).scalar_one_or_none()
        if customer is not None and customer.organization_id != organization.id:
            raise HTTPException(status_code=409, detail="Customer id is already in use.")
        if customer is None:
            customer = PingoCustomer(id=customer_id, organization_id=organization.id)
            db.add(customer)
        customer.company_name = str(customer_data.get("companyName") or "")
        customer.contact_person = str(customer_data.get("contactPerson") or "")
        customer.address = str(customer_data.get("address") or "")
        customer.email = str(customer_data.get("email") or "")
        customer.phone = str(customer_data.get("phone") or "")
        customer.gstin = gstin
        customer.archived = bool(customer_data.get("archived", False))

    for quotation_data in payload.quotations:
        quote_id = str(quotation_data.get("id") or "")
        existing = db.execute(
            select(PingoQuotation).where(PingoQuotation.id == quote_id)
        ).scalar_one_or_none() if quote_id else None
        if existing is not None and existing.organization_id != organization.id:
            raise HTTPException(status_code=409, detail="Quotation id is already in use.")
        _sync_quotation(db, organization, user.clerk_user_id, quotation_data, existing)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        logger.exception("Pingo Screens workspace constraint violation")
        raise HTTPException(status_code=409, detail="A quotation number or record id is already in use.") from None
    db.refresh(organization)
    return _workspace_data(db, organization)


@router.delete("/quotations/{quotation_id}", status_code=204)
def delete_quotation(
    quotation_id: str,
    user: User = Depends(get_pingo_user),
    db: Session = Depends(get_db),
):
    organization = _organization(db, user, create=False)
    if organization is None:
        raise HTTPException(status_code=404, detail="Quotation not found.")
    quotation = db.execute(
        select(PingoQuotation).where(
            PingoQuotation.id == quotation_id,
            PingoQuotation.organization_id == organization.id,
        )
    ).scalar_one_or_none()
    if quotation is None:
        raise HTTPException(status_code=404, detail="Quotation not found.")
    if quotation.status == "issued":
        raise HTTPException(status_code=409, detail="Issued quotations cannot be deleted.")
    _audit(db, organization.id, user.clerk_user_id, "quotation.deleted", quotation.id)
    db.delete(quotation)
    db.commit()


@router.post("/quotations/{quotation_id}/issue", response_model=IssueResponse)
def issue_quotation(
    quotation_id: str,
    payload: IssueRequest,
    user: User = Depends(get_pingo_user),
    db: Session = Depends(get_db),
):
    organization = _organization(db, user, create=False)
    if organization is None:
        raise HTTPException(status_code=404, detail="Quotation not found.")
    quotation = db.execute(
        select(PingoQuotation).where(
            PingoQuotation.id == quotation_id,
            PingoQuotation.organization_id == organization.id,
        )
    ).scalar_one_or_none()
    if quotation is None:
        raise HTTPException(status_code=404, detail="Quotation not found.")
    if quotation.status == "issued":
        raise HTTPException(status_code=409, detail="Quotation is already issued.")

    data = payload.quotation
    if data.get("id") != quotation.id:
        raise HTTPException(status_code=422, detail="Quotation identity does not match.")
    if int(data.get("version") or 0) != quotation.version:
        raise HTTPException(status_code=409, detail="Quotation changed since it was loaded. Reload before issuing.")
    totals = validate_and_calculate(data)
    if payload.totals != totals:
        raise HTTPException(status_code=422, detail="Submitted totals do not match the quotation calculations.")
    customer = _customer_for_org(db, organization.id, str(data.get("customerId") or ""))
    if customer is None:
        raise HTTPException(status_code=422, detail="Customer is required.")

    try:
        pdf_bytes = base64.b64decode(payload.pdf_base64, validate=True)
    except (binascii.Error, ValueError):
        raise HTTPException(status_code=422, detail="Issued PDF is not valid base64.") from None
    if len(pdf_bytes) > 25_000_000 or not pdf_bytes.startswith(b"%PDF-"):
        raise HTTPException(status_code=422, detail="Issued PDF must be a valid PDF of 25 MB or less.")

    customer_snapshot = {
        "companyName": customer.company_name,
        "contactPerson": customer.contact_person,
        "address": customer.address,
        "email": customer.email,
        "phone": customer.phone,
        "gstin": customer.gstin,
    }
    issued_at = datetime.now(timezone.utc)
    issued_data = {
        **data,
        "status": "issued",
        "customerSnapshot": customer_snapshot,
        "snapshot": {
            "customer": customer_snapshot,
            "company": payload.company,
            "issuedAt": issued_at.isoformat(),
            "totals": totals,
        },
        "updatedAt": issued_at.isoformat(),
    }
    _sync_quotation(db, organization, user.clerk_user_id, {**data, "status": "draft"}, quotation)
    quotation.status = "issued"
    quotation.document = issued_data
    quotation.customer_snapshot = customer_snapshot
    quotation.company_snapshot = payload.company
    quotation.issued_totals = totals
    quotation.issued_at = issued_at
    storage_path = f"{organization.id}/{quotation.id}/revision-{quotation.revision}.pdf"
    db.add(PingoIssuedDocument(
        id=uuid.uuid4(),
        quotation_id=quotation.id,
        organization_id=organization.id,
        storage_path=storage_path,
        sha256=hashlib.sha256(pdf_bytes).hexdigest(),
        pdf_bytes=pdf_bytes,
    ))
    _audit(
        db,
        organization.id,
        user.clerk_user_id,
        "quotation.issued",
        quotation.id,
        {"storagePath": storage_path, "sha256": hashlib.sha256(pdf_bytes).hexdigest()},
    )
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        logger.exception("Pingo Screens quotation issue constraint violation")
        raise HTTPException(status_code=409, detail="Quotation could not be issued due to a conflicting record.") from None
    db.refresh(quotation)
    return {"quotation": _quotation_data(quotation), "storage_path": storage_path}


@router.get("/quotations/{quotation_id}/pdf")
def issued_pdf(
    quotation_id: str,
    user: User = Depends(get_pingo_user),
    db: Session = Depends(get_db),
):
    organization = _organization(db, user, create=False)
    if organization is None:
        raise HTTPException(status_code=404, detail="Issued PDF not found.")
    document = db.execute(
        select(PingoIssuedDocument)
        .join(PingoQuotation, PingoQuotation.id == PingoIssuedDocument.quotation_id)
        .where(
            PingoIssuedDocument.quotation_id == quotation_id,
            PingoIssuedDocument.organization_id == organization.id,
            PingoQuotation.organization_id == organization.id,
        )
    ).scalar_one_or_none()
    if document is None:
        raise HTTPException(status_code=404, detail="Issued PDF not found.")
    quote = db.get(PingoQuotation, quotation_id)
    filename = re.sub(r"[^A-Za-z0-9._-]", "-", quote.quote_number) + ".pdf"
    return StreamingResponse(
        BytesIO(document.pdf_bytes),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
