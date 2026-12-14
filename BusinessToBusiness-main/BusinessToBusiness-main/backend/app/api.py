from __future__ import annotations
from collections import defaultdict
from datetime import datetime, timedelta, timezone, date
from decimal import Decimal
from io import BytesIO
import re
import secrets
import time
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Response, Request, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, EmailStr, Field, field_validator, ConfigDict
from sqlalchemy import select, func, or_, desc, delete
from sqlalchemy.orm import Session, selectinload
from openpyxl import Workbook

from .config import settings
from .db import get_db
from .deps import get_current_user, require_csrf, require_permission, ensure_workspace, has_permission, validate_session_token
from .security import verify_password, create_access_token, new_refresh_token, token_hash, new_csrf_token, hash_password, normalize_email, temporary_expired
from . import models as m
from .services import (
    stock_status, boq_rows, next_number, audit, create_quotation_from_inquiry, create_quotation_revision,
    recalc_quotation, replace_draft_quotation_items, estimate_inquiry,
    convert_quotation_to_order, update_order_status, create_invoice_from_order,
)
from .pdf import invoice_pdf, quotation_pdf

router = APIRouter(prefix="/api/v1")
ADMIN_ROLES = {"ADMIN", "SUPER_ADMIN"}
_LOGIN_ATTEMPTS: dict[str, list[float]] = defaultdict(list)


# ---------- schemas ----------
class LoginIn(BaseModel):
    email: EmailStr
    password: str

    @field_validator("email", mode="before")
    @classmethod
    def normalized_email(cls, value):
        return normalize_email(value)


class ProfileUpdate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    phone: str | None = Field(default=None, max_length=60)


class UserIn(BaseModel):
    name: str
    email: EmailStr
    phone: str | None = None
    password: str = Field(min_length=8)
    role: str = "USER"
    workspaces: list[str] = []
    permissions: list[str] = []


class AccountInviteIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    email: EmailStr
    phone: str | None = None
    role: str = "USER"
    workspaces: list[str] = Field(default_factory=lambda: ["LIGHTING", "AUTOMATION"])


class ManagedAccountIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    email: EmailStr
    temporary_password: str = Field(min_length=8, max_length=128)
    phone: str | None = None
    role: str = "USER"
    project_ids: list[str] = Field(default_factory=list)


class ProjectAssignmentsIn(BaseModel):
    project_ids: list[str] = Field(default_factory=list)


class ManagedAccessIn(BaseModel):
    project_ids: list[str] = Field(default_factory=list)
    workspaces: list[str] = Field(default_factory=list)
    permissions: list[str] = Field(default_factory=list)


class ProductIn(BaseModel):
    workspace: str
    category_id: str
    family_id: str | None = None
    sku: str
    name: str
    internal_name: str | None = None
    variant_name: str | None = None
    model_number: str | None = None
    barcode: str | None = None
    manufacturer: str | None = None
    search_tags: list[str] = []
    description: str | None = None
    full_description: str | None = None
    highlights: list[str] = []
    features: list[str] = []
    applications: list[str] = []
    installation_summary: str | None = None
    care_guide: str | None = None
    warranty_summary: str | None = None
    internal_notes: str | None = None
    brand: str = "AlphaNumeric"
    on_hand: Decimal = 0
    reorder_level: Decimal = 10
    unit: str = "Nos"
    price: Decimal = 0
    cost: Decimal | None = Field(default=None, ge=0)
    mrp_price: Decimal | None = Field(default=None, ge=0)
    project_price: Decimal | None = Field(default=None, ge=0)
    dealer_price: Decimal | None = Field(default=None, ge=0)
    reseller_price: Decimal | None = Field(default=None, ge=0)
    currency: str = Field(default="INR", pattern=r"^[A-Z]{3}$")
    minimum_order_quantity: Decimal = Field(default=1, gt=0)
    pricing_status: str = Field(default="DRAFT", pattern=r"^(DRAFT|PRICE_REQUIRED|PENDING_APPROVAL|APPROVED|REJECTED)$")
    tax_rate: Decimal = 18
    hsn_sac: str | None = None
    specs: dict = {}
    lead_time_days: int | None = Field(default=None, ge=0)
    warranty: str | None = None


class CustomerIn(BaseModel):
    company_name: str = Field(min_length=1)
    contact_person: str | None = None
    email: EmailStr | None = None
    phone: str | None = None
    gstin: str | None = None
    address: str | None = None
    city: str | None = None
    state: str | None = None


class PartnerIn(BaseModel):
    business_name: str = Field(min_length=1)
    mobile: str = Field(min_length=5)
    email: EmailStr
    address: str = Field(min_length=1)


class RequirementIn(BaseModel):
    product_id: str
    quantity: Decimal = Field(gt=0)
    notes: str | None = None


class RoomIn(BaseModel):
    id: str | None = None
    key: str | None = None
    parent_room_id: str | None = None
    parent_key: str | None = None
    name: str = Field(min_length=1)
    room_type: str | None = None
    area: Decimal | None = Field(default=None, ge=0)
    occupancy: int | None = Field(default=None, ge=0)
    notes: str | None = None
    requirements: list[RequirementIn] = []


class FloorIn(BaseModel):
    id: str | None = None
    name: str = Field(min_length=1)
    rooms: list[RoomIn] = []


class InquiryCreate(BaseModel):
    workspace: str = "LIGHTING"
    number: str | None = Field(default=None, min_length=1, max_length=40)
    customer_id: str | None = None
    customer: CustomerIn | None = None
    project_id: str | None = None
    building_id: str | None = None
    project_name: str = Field(min_length=1)
    address: str | None = None
    city: str | None = None
    state: str | None = None
    partner: PartnerIn | None = None
    building_name: str = "Tower A"
    floors_data: list[FloorIn] = []
    wizard_step: int = Field(default=1, ge=1, le=5)
    notes: str | None = None
    # Legacy request shape kept for existing clients.
    floors: int | None = Field(default=None, ge=1)
    room_names: list[str] | None = None
    requirements: list[dict] | None = None


class InquiryUpdate(BaseModel):
    workspace: str | None = None
    number: str | None = Field(default=None, min_length=1, max_length=40)
    customer_id: str | None = None
    customer: CustomerIn | None = None
    building_id: str | None = None
    project_name: str | None = None
    address: str | None = None
    city: str | None = None
    state: str | None = None
    partner: PartnerIn | None = None
    remove_partner: bool = False
    building_name: str | None = None
    floors_data: list[FloorIn] | None = None
    wizard_step: int | None = Field(default=None, ge=1, le=5)
    notes: str | None = None


class StatusIn(BaseModel):
    status: str


class StockIn(BaseModel):
    quantity: Decimal
    reason: str = "Manual adjustment"


class DiscountIn(BaseModel):
    discount_percent: Decimal = 0


class ProjectUserIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    confirm_existing_user: bool = False
    onboarding_method: str = Field(default="SETUP_LINK", pattern="^(SETUP_LINK|TEMPORARY_PASSWORD)$")
    send_invitation: bool = True
    application_access: list[str] | None = None
    existing_user_id: str | None = None
    name: str | None = None
    email: EmailStr | None = None
    phone: str | None = None
    role: str = "PROJECT_USER"
    status: str = "ACTIVE"
    permissions: list[str] | None = None
    building_id: str | None = None


class ProjectUserUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    application_access: list[str] | None = None
    role: str | None = None
    status: str | None = None
    name: str | None = None
    phone: str | None = None
    permissions: list[str] | None = None
    building_id: str | None = None


class ProductRequestItemIn(BaseModel):
    product_id: str
    quantity: Decimal = Field(gt=0)
    room_id: str
    notes: str | None = None


class ProductRequestIn(BaseModel):
    project_id: str
    workspace: str = "LIGHTING"
    items: list[ProductRequestItemIn] = Field(min_length=1)
    notes: str | None = None


def f(v):
    return float(v or 0)


def document_filename(prefix: str, number: str, subject: str) -> str:
    safe_number = re.sub(r"[^A-Za-z0-9._-]+", "-", number).strip("-") or prefix
    safe_subject = re.sub(r"[^A-Za-z0-9._-]+", "-", subject).strip("-")[:80] or "Document"
    return f"{prefix}_{safe_number}_{safe_subject}.pdf"


def pdf_disposition(filename: str, download: bool) -> str:
    return f'{"attachment" if download else "inline"}; filename="{filename}"'


def amount_in_words(value: Decimal) -> str:
    ones = ["", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine",
            "Ten", "Eleven", "Twelve", "Thirteen", "Fourteen", "Fifteen", "Sixteen",
            "Seventeen", "Eighteen", "Nineteen"]
    tens = ["", "", "Twenty", "Thirty", "Forty", "Fifty", "Sixty", "Seventy", "Eighty", "Ninety"]

    def under_thousand(number: int) -> str:
        parts: list[str] = []
        if number >= 100:
            parts.extend([ones[number // 100], "Hundred"]); number %= 100
        if number >= 20:
            parts.append(tens[number // 10]); number %= 10
        if number:
            parts.append(ones[number])
        return " ".join(parts)

    rupees = int(value)
    paise = int((value - Decimal(rupees)).quantize(Decimal("0.01")) * 100)
    if rupees == 0:
        words = "Zero"
    else:
        parts: list[str] = []
        for divisor, label in [(10_000_000, "Crore"), (100_000, "Lakh"), (1_000, "Thousand")]:
            if rupees >= divisor:
                parts.extend([under_thousand(rupees // divisor), label]); rupees %= divisor
        if rupees:
            parts.append(under_thousand(rupees))
        words = " ".join(parts)
    suffix = f" and {under_thousand(paise)} Paise" if paise else ""
    return f"Indian Rupees {words}{suffix} Only"


def iso(v):
    return v.isoformat() if v else None


def admin_required(user: m.User):
    if user.role not in {"ADMIN", "SUPER_ADMIN"}:
        raise HTTPException(403, "Admin access required")


def accessible_project_ids(db: Session, user: m.User) -> set[str]:
    if user.role == "SUPER_ADMIN":
        return set(db.scalars(select(m.Project.id).where(m.Project.status != "ARCHIVED")).all())
    if user.role == "ADMIN":
        rows = db.scalars(select(m.Project).where(m.Project.owner_id == user.id, m.Project.status != "ARCHIVED")).all()
    else:
        assigned = select(m.ProjectUser.project_id).where(
            m.ProjectUser.user_id == user.id, m.ProjectUser.status == "ACTIVE")
        rows = db.scalars(select(m.Project).where(m.Project.id.in_(assigned), m.Project.status != "ARCHIVED")).all()
    active = getattr(user, "_active_workspace", None)
    return {p.id for p in rows if
            (allowed := set(p.workspace_scope or []).intersection(membership_workspaces(db, user, p.id) or set()))
            and (not active or active in allowed)}


def can_manage_customer(db: Session, user: m.User, customer_id: str) -> bool:
    if user.role == "SUPER_ADMIN":
        return True
    if user.role != "ADMIN":
        return False
    customer = db.get(m.Customer, customer_id)
    if not customer:
        return False
    if customer.created_by_id == user.id:
        return True
    return bool(db.scalar(select(m.Project.id).where(
        m.Project.customer_id == customer_id, m.Project.owner_id == user.id, m.Project.status != "ARCHIVED"
    ).limit(1)))


def ensure_project_access(db: Session, user: m.User, project_id: str):
    project = db.get(m.Project, project_id)
    if not project or project.status == "ARCHIVED": raise HTTPException(404, "Project not found")
    active = getattr(user, "_active_workspace", None)
    permitted = set(project.workspace_scope or [])
    if active and active not in permitted:
        raise HTTPException(403, "Project does not belong to the active application")
    if user.role != "SUPER_ADMIN" and not permitted.intersection(user.workspaces or []):
        raise HTTPException(403, "Project application access denied")
    if user.role == "SUPER_ADMIN":
        return
    if user.role == "ADMIN":
        if project.owner_id != user.id:
            raise HTTPException(403, "This project belongs to another administrator")
        return
    membership = db.scalar(select(m.ProjectUser).where(
        m.ProjectUser.project_id == project_id,
        m.ProjectUser.user_id == user.id,
        m.ProjectUser.status == "ACTIVE",
    ).limit(1))
    if (not membership or
        not permitted.intersection(user.workspaces or []).intersection(membership.workspace_scope if membership.workspace_scope is not None else permitted) or
        (active and membership.workspace_scope is not None and active not in membership.workspace_scope)):
        raise HTTPException(403, "You do not have access to this project/application")


def ensure_building_access(db: Session, user: m.User, project_id: str, building_id: str):
    """Resolve the building before applying its membership boundary."""
    ensure_project_access(db, user, project_id)
    building = db.get(m.Building, building_id)
    if not building or building.project_id != project_id:
        raise HTTPException(404, "Building not found in this project")
    if user.role == "SUPER_ADMIN":
        return
    if user.role == "ADMIN":
        project = db.get(m.Project, project_id)
        if not project or project.owner_id != user.id:
            raise HTTPException(403, "This building belongs to another administrator")
        return
    membership = db.scalar(select(m.ProjectUser).where(
        m.ProjectUser.project_id == project_id,
        m.ProjectUser.user_id == user.id,
        m.ProjectUser.status == "ACTIVE",
    ))
    if not membership or (membership.building_id and membership.building_id != building_id):
        raise HTTPException(403, "You do not have access to this building")


def project_permissions(db: Session, user: m.User, project_id: str) -> set[str]:
    if user.role == "SUPER_ADMIN":
        return {"*"}
    if user.role == "ADMIN":
        project = db.get(m.Project, project_id)
        return {"*"} if project and project.owner_id == user.id else set()
    membership = db.scalar(select(m.ProjectUser).where(
        m.ProjectUser.project_id == project_id,
        m.ProjectUser.user_id == user.id,
        m.ProjectUser.status == "ACTIVE",
    ))
    if not membership:
        return set()
    active = getattr(user, "_active_workspace", None)
    if active and membership.workspace_scope is not None and active not in membership.workspace_scope: return set()
    return set(membership.permissions or [])


def has_project_permission(db: Session, user: m.User, project_id: str, permission: str) -> bool:
    permissions = project_permissions(db, user, project_id)
    return "*" in permissions or permission in permissions


def require_project_permission(db: Session, user: m.User, project_id: str, permission: str) -> None:
    ensure_project_access(db, user, project_id)
    if not has_project_permission(db, user, project_id, permission):
        raise HTTPException(403, "Your project role does not allow this operation")


def ensure_project_application(db, user, project_id, workspace):
    ensure_project_access(db, user, project_id)
    ensure_workspace(user, workspace)
    project = db.get(m.Project, project_id)
    allowed = membership_workspaces(db, user, project_id)
    if workspace not in (project.workspace_scope or []) or (allowed is not None and workspace not in allowed):
        raise HTTPException(403, "Application is outside this project assignment")


def membership_workspaces(db, user, project_id):
    if user.role == "SUPER_ADMIN": return None
    if user.role == "ADMIN": return set(user.workspaces or [])
    row = db.scalar(select(m.ProjectUser).where(m.ProjectUser.project_id == project_id, m.ProjectUser.user_id == user.id, m.ProjectUser.status == "ACTIVE"))
    return set(user.workspaces or []).intersection(row.workspace_scope if row and row.workspace_scope is not None else (user.workspaces or []))


def membership_scope(db: Session, user: m.User, project_id: str) -> str | None:
    if user.role in ADMIN_ROLES: return None
    return db.scalar(select(m.ProjectUser.building_id).where(
        m.ProjectUser.project_id == project_id, m.ProjectUser.user_id == user.id,
        m.ProjectUser.status == "ACTIVE"))


def ensure_record_access(db: Session, user: m.User, row, permission: str | None = None):
    pid = row.project_id or row.order.project_id
    ensure_project_access(db, user, pid)
    ensure_workspace(user, row.workspace)
    if user.role not in ADMIN_ROLES:
        membership = db.scalar(select(m.ProjectUser).where(m.ProjectUser.project_id == pid,
            m.ProjectUser.user_id == user.id, m.ProjectUser.status == "ACTIVE"))
        if membership and membership.workspace_scope is not None and row.workspace not in membership.workspace_scope:
            raise HTTPException(403, "Assignment does not include this application")
    building = getattr(row, "building_id", None)
    if building: ensure_building_access(db, user, pid, building)
    elif membership_scope(db, user, pid):
        raise HTTPException(403, "This project-wide record includes other buildings")
    if permission: require_project_permission(db, user, pid, permission)


def filter_records(db: Session, user: m.User, rows):
    result = []
    for row in rows:
        try: ensure_record_access(db, user, row)
        except HTTPException: continue
        result.append(row)
    return result


def can_view_commercial(db: Session, user: m.User, project_id: str) -> bool:
    return user.role == "SUPER_ADMIN" or has_project_permission(db, user, project_id, "commercial.documents.view")


def can_view_prices(db: Session, user: m.User, project_id: str) -> bool:
    return user.role == "SUPER_ADMIN" or has_project_permission(db, user, project_id, "commercial.prices.view")


def user_out(u: m.User):
    return {"id": u.id, "name": u.name, "email": u.email, "phone": u.phone, "role": u.role,
            "status": u.status, "partner_id": u.partner_id, "workspaces": u.workspaces or [], "permissions": u.permissions or [],
            "must_change_password": u.must_change_password, "last_login": iso(u.last_login),
            "created_by_id": u.created_by_id}


def customer_out(c: m.Customer):
    return {"id": c.id, "company_name": c.company_name, "contact_person": c.contact_person,
            "email": c.email, "phone": c.phone, "gstin": c.gstin, "address": c.address,
            "city": c.city, "state": c.state, "status": c.status, "created_at": iso(c.created_at),
            "updated_at": iso(c.updated_at)}


def partner_out(p: m.Partner | None):
    if not p:
        return None
    return {"id": p.id, "business_name": p.business_name, "mobile": p.mobile,
            "email": p.email, "address": p.address, "created_at": iso(p.created_at)}


def product_out(p: m.Product, include_price: bool = True, include_internal: bool = True):
    # Exact sellable-variant media is authoritative.  ProductMedia rows that
    # belong to a variant also appear through ProductFamily.media because they
    # retain the family FK for catalogue grouping, so blindly concatenating the
    # two relationships duplicates those rows and can incorrectly put a
    # family-level primary image ahead of the variant primary image.
    from .catalogue_service import effective_media, get_effective_specs
    from sqlalchemy.orm import object_session
    exact_media = effective_media(p)
    family_fallback = [
        item for item in (p.family.media if p.family else [])
        if item.product_id is None and item.product_model_id is None and item.archived_at is None
    ]
    source_media = exact_media if exact_media else family_fallback
    media_rows = sorted(
        source_media,
        key=lambda item: (not item.is_primary, item.sort_order, item.created_at, item.id),
    )
    media = [{"id": item.id, "url": f"/api/v1/product-media/{item.id}/file",
              "media_type": item.media_type, "alt_text": item.alt_text,
              "caption": item.caption, "sort_order": item.sort_order,
              "is_primary": item.is_primary, "width": item.width, "height": item.height}
             for item in media_rows]
    legacy_images = [{"id": f"legacy-{idx}", "url": url, "media_type": "image",
                      "alt_text": p.name, "caption": None, "sort_order": idx,
                      "is_primary": idx == 0, "width": None, "height": None}
                     for idx, url in enumerate(p.images or []) if isinstance(url, str)]
    if not media:
        media = legacy_images
    out = {"id": p.id, "workspace": p.workspace, "category_id": p.category_id,
           "category": p.category.name if p.category else "", "sku": p.sku, "name": p.name,
           "description": p.description, "full_description": p.full_description,
           "brand": p.brand, "manufacturer": p.manufacturer or p.brand,
           "barcode": p.barcode, "search_tags": p.search_tags or [], "status": p.status,
           "on_hand": f(p.on_hand), "reserved": f(p.reserved), "available": f(p.available),
           "reorder_level": f(p.reorder_level), "unit": p.unit, "tax_rate": f(p.tax_rate),
           "hsn_sac": p.hsn_sac, "specs": p.specs or {}, "images": [x["url"] for x in media],
           "media": media, "primary_image_url": media[0]["url"] if media else None,
           "family_id": p.family_id, "family_name": p.family.name if p.family else p.name,
           "variant_name": p.variant_name or p.name, "model_number": p.model_number,
           "highlights": p.highlights or [],
           "features": p.features or ((p.family.features if p.family else []) or []),
           "applications": p.applications or ((p.family.applications if p.family else []) or []),
           "installation_summary": p.installation_summary, "care_guide": p.care_guide,
           "warranty_summary": p.warranty_summary,
           "suitability_guidance": p.family.suitability_guidance if p.family else None,
           "lead_time_days": p.lead_time_days, "warranty": p.warranty,
           "currency": p.currency, "minimum_order_quantity": f(p.minimum_order_quantity),
           "pricing_status": p.pricing_status,
           "stock_status": stock_status(p)}
    if include_price:
        out["price"] = f(p.price)
        out["cost"] = f(p.cost) if p.cost is not None else None
        out.update({"internal_name": p.internal_name, "internal_notes": p.internal_notes,
                    "mrp_price": f(p.mrp_price) if p.mrp_price is not None else None,
                    "project_price": f(p.project_price) if p.project_price is not None else None,
                    "dealer_price": f(p.dealer_price) if p.dealer_price is not None else None,
                    "reseller_price": f(p.reseller_price) if p.reseller_price is not None else None})
    else:
        out.pop("on_hand", None); out.pop("reserved", None); out.pop("reorder_level", None)
    if not include_internal:
        for key in ["cost", "internal_name", "internal_notes", "dealer_price", "reseller_price", "on_hand", "reserved", "reorder_level"]: out.pop(key, None)
    out['product_model_id'] = p.product_model_id
    out['variant_specs'] = p.specs or {}
    if p.product_model:
        out['product_model_name'] = p.product_model.name
        out['description'] = p.description or p.product_model.description
        out['warranty'] = p.warranty or p.product_model.warranty
        out['lead_time_days'] = p.lead_time_days if p.lead_time_days is not None else p.product_model.lead_time_days
    db = object_session(p)
    if db:
        resolved = get_effective_specs(db, p, 'show_in_catalogue')
        out['effective_specs'] = resolved
        out['specs'] = {**((p.specs or {}) if p.variation_signature is None else {}), **{x['code']: x['value'] for x in resolved}}
    return out


def project_basic(p: m.Project):
    return {"id": p.id, "customer_id": p.customer_id, "name": p.name, "city": p.city,
            "state": p.state, "address": p.address, "status": p.status,
            "workspaces": p.workspace_scope or [], "created_at": iso(p.created_at),
            "updated_at": iso(p.updated_at),
            "owner": {"id": p.owner.id, "name": p.owner.name} if p.owner else None}


def inquiry_out(i: m.Inquiry, user=None, db=None):
    return {"id": i.id, "number": i.number, "customer": customer_out(i.customer),
            "project": project_basic(i.project), "workspace": i.workspace,
            "workspace_scope": i.workspace_scope or [i.workspace],
            "owner": {"id": i.owner.id, "name": i.owner.name}, "status": i.status,
            "source": i.source, "wizard_step": i.wizard_step, "notes": i.notes,
            "building_id": i.building_id, "building_name": i.building.name if i.building else None,
            "is_project_wide": i.is_project_wide,
            "estimated_value": f(i.estimated_value) if user is None or can_view_prices(db, user, i.project_id) else None, "submitted_at": iso(i.submitted_at),
            "created_at": iso(i.created_at), "updated_at": iso(i.updated_at)}


def quote_out(q: m.Quotation, db: Session, with_items=True, include_price: bool = True):
    d = {"id": q.id, "number": q.number, "inquiry_id": q.inquiry_id,
         "customer": customer_out(q.customer), "project": project_basic(q.project),
         "workspace": q.workspace, "status": q.status, "quotation_date": iso(q.quotation_date),
         "building_id": q.building_id, "valid_until": iso(q.valid_until),
         "payment_terms": q.payment_terms, "delivery_terms": q.delivery_terms,
         "warranty_terms": q.warranty_terms, "notes": q.notes, "revision": q.revision,
         "supersedes_id": q.supersedes_id, "sent_at": iso(q.sent_at), "accepted_at": iso(q.accepted_at)}
    if include_price:
        d.update({"discount_percent": f(q.discount_percent), "subtotal": f(q.subtotal),
                  "discount_amount": f(q.discount_amount), "tax_total": f(q.tax_total),
                  "grand_total": f(q.grand_total)})
    if with_items:
        d["items"] = []
        quotation_items=db.scalars(
            select(m.QuotationItem)
            .options(selectinload(m.QuotationItem.product))
            .where(m.QuotationItem.quotation_id == q.id)
        ).all()
        for x in quotation_items:
            raw_description=(x.product.description or x.product.full_description or x.product.variant_name or x.description
                             if x.product else x.description)
            product_description=re.sub(r"\s+"," ",re.sub(r"<[^>]+>"," ",raw_description or "")).strip()
            item = {"id": x.id, "product_id": x.product_id, "description": x.description,
                    "product_description": product_description or x.description,
                    "sku": x.sku, "qty": f(x.qty), 'catalogue_snapshot':x.catalogue_snapshot or {}}
            if include_price:
                item.update({"rate": f(x.rate), "tax_rate": f(x.tax_rate), "amount": f(x.amount)})
            d["items"].append(item)
    return d


def order_out(o: m.Order, db: Session, with_items=True, include_price: bool = True):
    d = {"id": o.id, "number": o.number, "quotation_id": o.quotation_id,
         "customer": customer_out(o.customer), "project": project_basic(o.project),
         "workspace": o.workspace, "status": o.status, "building_id": o.building_id,
         "order_date": iso(o.order_date), "delivery_date": iso(o.delivery_date),
         "delivery_address": o.delivery_address, "dispatch_reference": o.dispatch_reference,
         "dispatched_at": iso(o.dispatched_at)}
    if include_price:
        d.update({"subtotal": f(o.subtotal), "tax_total": f(o.tax_total), "grand_total": f(o.grand_total)})
    if with_items:
        d["items"] = []
        for x in db.scalars(select(m.OrderItem).where(m.OrderItem.order_id == o.id)).all():
            item = {"id": x.id, "product_id": x.product_id, "description": x.description,
                    "sku": x.sku, "qty": f(x.qty)}
            if include_price:
                item.update({"rate": f(x.rate), "tax_rate": f(x.tax_rate), "amount": f(x.amount)})
            d["items"].append(item)
    return d


def invoice_out(inv: m.Invoice, db: Session, include_price: bool = True):
    project = inv.project or (inv.order.project if inv.order else None)
    payments = db.scalars(select(m.InvoicePayment).where(m.InvoicePayment.invoice_id == inv.id).order_by(m.InvoicePayment.paid_at)).all()
    paid = sum((Decimal(row.amount) for row in payments), Decimal("0"))
    credits = db.scalar(select(func.coalesce(func.sum(m.FinancialDocument.grand_total), 0)).where(
        m.FinancialDocument.invoice_id == inv.id, m.FinancialDocument.document_type == "CREDIT_NOTE",
        m.FinancialDocument.status == "ISSUED")) or 0
    debits = db.scalar(select(func.coalesce(func.sum(m.FinancialDocument.grand_total), 0)).where(
        m.FinancialDocument.invoice_id == inv.id, m.FinancialDocument.document_type == "DEBIT_NOTE",
        m.FinancialDocument.status == "ISSUED")) or 0
    adjusted_total = Decimal(inv.grand_total) - Decimal(credits) + Decimal(debits)
    result = {"id": inv.id, "number": inv.number, "order_id": inv.order_id,
            "order_number": inv.order.number if inv.order else None,
            "customer": customer_out(inv.customer), "project": project_basic(project) if project else None,
            "building_id": inv.building_id, "workspace": inv.workspace, "status": inv.status,
            "invoice_date": iso(inv.invoice_date), "due_date": iso(inv.due_date),
            "place_of_supply": inv.place_of_supply,
            "company": {"name": settings.company_name, "gstin": settings.company_gstin,
                        "pan": settings.company_pan, "address": settings.company_address,
                        "phone": settings.company_phone, "email": settings.company_email,
                        "logo_path": settings.company_logo_path},
            "bank": {"name": settings.bank_name, "account_name": settings.bank_account_name,
                     "account_number": settings.bank_account_number, "ifsc": settings.bank_ifsc},
            "payments": [{"id": row.id, "amount": f(row.amount), "method": row.method,
                          "reference": row.reference, "paid_at": iso(row.paid_at), "notes": row.notes}
                         for row in payments]}
    result["items"] = []
    for x in db.scalars(select(m.InvoiceItem).where(m.InvoiceItem.invoice_id == inv.id)).all():
        item = {"description": x.description, "sku": x.sku, "hsn_sac": x.hsn_sac,
                "qty": f(x.qty), "unit": x.unit}
        if include_price:
            item.update({"rate": f(x.rate), "tax_rate": f(x.tax_rate), "amount": f(x.amount)})
        result["items"].append(item)
    if include_price:
        result.update({"subtotal": f(inv.subtotal), "cgst": f(inv.cgst), "sgst": f(inv.sgst),
                       "igst": f(inv.igst), "round_off": f(inv.round_off), "grand_total": f(inv.grand_total),
                       "credit_note_total": f(credits), "debit_note_total": f(debits),
                       "adjusted_total": f(adjusted_total), "paid_total": f(paid), "balance_due": f(adjusted_total - paid),
                       "amount_in_words": amount_in_words(Decimal(inv.grand_total))})
    if not include_price:
        for payment in result["payments"]:
            payment.pop("amount", None); payment.pop("notes", None)
    return result


def project_user_out(pu: m.ProjectUser):
    from sqlalchemy.orm import object_session
    db = object_session(pu)
    invitation = db.scalar(select(m.CustomerInvitation).where(
        m.CustomerInvitation.user_id == pu.user_id, m.CustomerInvitation.project_id == pu.project_id
    ).order_by(desc(m.CustomerInvitation.created_at)).limit(1)) if db else None
    return {"id": pu.id, "project_id": pu.project_id, "user_id": pu.user_id,
            "building_id": pu.building_id, "workspace_scope": pu.workspace_scope, "role": pu.role, "permissions": pu.permissions or [], "status": pu.status, "created_at": iso(pu.created_at),
            "user": user_out(pu.user), "onboarding": ({"id": invitation.id, "status": invitation.status,
                "method": invitation.onboarding_method, "email_dispatch_state": invitation.email_dispatch_state,
                "expires_at": iso(invitation.expires_at)} if invitation else None)}


def project_structure(db: Session, project_id: str, inquiry_id: str | None = None, include_price: bool = True,
                      workspace: str | None = None, building_id: str | None = None, user_workspace_filter: set | None = None):
    buildings = db.scalars(select(m.Building).where(m.Building.project_id == project_id, m.Building.status == "ACTIVE")
                           .order_by(m.Building.sort_order, m.Building.name)).all()
    if building_id:
        buildings = [building for building in buildings if building.id == building_id]
    building_ids = [row.id for row in buildings]
    floors = db.scalars(select(m.Floor).where(m.Floor.building_id.in_(building_ids), m.Floor.status == "ACTIVE")
                        .order_by(m.Floor.sort_order, m.Floor.name)).all() if building_ids else []
    floor_ids = [row.id for row in floors]
    rooms = db.scalars(select(m.Room).where(m.Room.floor_id.in_(floor_ids), m.Room.status == "ACTIVE")
                       .order_by(m.Room.sort_order, m.Room.name)).all() if floor_ids else []
    room_ids = [row.id for row in rooms]

    products_by_room: dict[str, list[dict]] = defaultdict(list)
    product_options = (
        selectinload(m.RoomRequirement.product).selectinload(m.Product.category),
        selectinload(m.RoomRequirement.product).selectinload(m.Product.family).selectinload(m.ProductFamily.media),
        selectinload(m.RoomRequirement.product).selectinload(m.Product.media),
    )
    if inquiry_id and room_ids:
        requirements = db.scalars(select(m.RoomRequirement).options(*product_options).where(
            m.RoomRequirement.inquiry_id == inquiry_id, m.RoomRequirement.room_id.in_(room_ids)
        )).unique().all()
        for row in requirements:
            if workspace and row.product.workspace != workspace: continue
            if user_workspace_filter is not None and row.product.workspace not in user_workspace_filter: continue
            products_by_room[row.room_id].append({"id": row.id, "product": product_out(row.product, include_price, include_internal=False),
                                                  "quantity": f(row.quantity), "unit": row.unit,
                                                  "notes": row.notes, "inquiry_id": row.inquiry_id,
                                                  "approval_status": "ADDED", "source": "INQUIRY"})
    elif room_ids:
        selection_stmt = select(m.RoomProduct).join(m.Product).options(
            selectinload(m.RoomProduct.product).selectinload(m.Product.category),
            selectinload(m.RoomProduct.product).selectinload(m.Product.family).selectinload(m.ProductFamily.media),
            selectinload(m.RoomProduct.product).selectinload(m.Product.media),
        ).where(m.RoomProduct.room_id.in_(room_ids))
        if workspace: selection_stmt = selection_stmt.where(m.Product.workspace == workspace)
        selections = db.scalars(selection_stmt.order_by(m.RoomProduct.created_at)).unique().all()
        selected_scopes = {(row.room_id, row.product.workspace) for row in selections}
        for row in selections:
            if user_workspace_filter is not None and row.product.workspace not in user_workspace_filter: continue
            products_by_room[row.room_id].append({"id": row.id, "product": product_out(row.product, include_price, include_internal=False),
                                                  "quantity": f(row.quantity), "unit": row.unit,
                                                  "notes": row.notes, "inquiry_id": row.linked_inquiry_id,
                                                  "approval_status": row.approval_status, "source": row.source})
        legacy_rooms = room_ids
        if legacy_rooms:
            legacy_stmt = select(m.RoomRequirement).join(m.Inquiry).join(m.Product).options(*product_options).where(
                m.RoomRequirement.room_id.in_(legacy_rooms), m.Inquiry.project_id == project_id
            )
            if workspace: legacy_stmt = legacy_stmt.where(m.Inquiry.workspace == workspace, m.Product.workspace == workspace)
            legacy = db.scalars(legacy_stmt.order_by(desc(m.Inquiry.updated_at), desc(m.RoomRequirement.id))).unique().all()
            seen: set[tuple[str, str]] = set()
            for row in legacy:
                if (row.room_id, row.product.workspace) in selected_scopes: continue
                if row.product.workspace in (row.room.selections_initialized or []): continue
                if user_workspace_filter is not None and row.product.workspace not in user_workspace_filter: continue
                key = (row.room_id, row.product_id)
                if key in seen:
                    continue
                seen.add(key)
                products_by_room[row.room_id].append({"id": row.id, "product": product_out(row.product, include_price, include_internal=False),
                                                      "quantity": f(row.quantity), "unit": row.unit,
                                                      "notes": row.notes, "inquiry_id": row.inquiry_id,
                                                      "approval_status": "ADDED", "source": "INQUIRY"})

    boards = db.scalars(select(m.MainBoard).where(m.MainBoard.floor_id.in_(floor_ids))).all() if floor_ids else []
    floor_board_count: dict[str, int] = defaultdict(int)
    room_board_count: dict[str, int] = defaultdict(int)
    for board in boards:
        floor_board_count[board.floor_id] += board.quantity
        if board.room_id:
            room_board_count[board.room_id] += board.quantity
    rooms_by_floor: dict[str, list[m.Room]] = defaultdict(list)
    for room in rooms:
        rooms_by_floor[room.floor_id].append(room)
    floors_by_building: dict[str, list[m.Floor]] = defaultdict(list)
    for floor in floors:
        floors_by_building[floor.building_id].append(floor)

    structures = []
    for building in buildings:
        floors_out = []
        for floor in floors_by_building[building.id]:
            rooms_out = []
            for room in rooms_by_floor[floor.id]:
                products = products_by_room[room.id]
                rooms_out.append({"id": room.id, "parent_room_id": room.parent_room_id, "name": room.name, "room_type": room.room_type,
                                  "area": f(room.area) if room.area is not None else None,
                                  "occupancy": room.occupancy, "notes": room.notes,
                                  "requirements": products, "product_quantity": sum(x["quantity"] for x in products),
                                  "unique_product_count": len(products),
                                  "main_board_count": room_board_count[room.id],
                                  "configuration_status": "CONFIGURED" if products else "NOT_CONFIGURED"})
            floors_out.append({"id": floor.id, "name": floor.name, "sort_order": floor.sort_order,
                               "rooms": rooms_out, "room_count": len(rooms_out),
                               "main_board_count": floor_board_count[floor.id],
                               "unique_product_count": len({item["product"]["id"] for room in rooms_out for item in room["requirements"]}),
                               "product_quantity": sum(room["product_quantity"] for room in rooms_out),
                               "configuration_status": "CONFIGURED" if rooms_out and all(room["requirements"] for room in rooms_out) else "IN_PROGRESS"})
        structures.append({"id": building.id, "project_id": building.project_id, "name": building.name,
                           "code": building.code, "building_type": building.building_type,
                           "address": building.address, "status": building.status,
                           "floors": floors_out, "floor_count": len(floors_out),
                           "room_count": sum(len(floor["rooms"]) for floor in floors_out),
                           "main_board_count": sum(floor["main_board_count"] for floor in floors_out),
                           "unique_product_count": len({item["product"]["id"] for floor in floors_out for room in floor["rooms"] for item in room["requirements"]}),
                           "product_quantity": sum(floor["product_quantity"] for floor in floors_out)})
    return structures


def activity_for(db: Session, entity_type: str, entity_id: str):
    rows = db.scalars(select(m.AuditLog).where(
        m.AuditLog.entity_type == entity_type, m.AuditLog.entity_id == entity_id
    ).order_by(desc(m.AuditLog.created_at))).all()
    actor_ids = {r.actor_id for r in rows if r.actor_id}
    actors = {u.id: u.name for u in db.scalars(select(m.User).where(m.User.id.in_(actor_ids))).all()} if actor_ids else {}
    return [{"id": r.id, "actor": actors.get(r.actor_id, "System"), "action": r.action,
             "metadata": r.metadata_json or {}, "created_at": iso(r.created_at)} for r in rows]


def set_auth_cookies(response: Response, user: m.User, refresh: str, csrf: str, session_id: str):
    response.set_cookie("access_token", create_access_token(user.id, user.auth_version, session_id), httponly=True,
                        secure=settings.cookie_secure, samesite="lax",
                        max_age=settings.access_token_minutes*60, path="/")
    response.set_cookie("refresh_token", refresh, httponly=True, secure=settings.cookie_secure,
                        samesite="lax", max_age=settings.refresh_token_days*86400, path="/api/v1/auth")
    response.set_cookie("csrf_token", csrf, httponly=False, secure=settings.cookie_secure,
                        samesite="lax", max_age=settings.refresh_token_days*86400, path="/")


# ---------- auth ----------
@router.post("/auth/login")
def login(body: LoginIn, response: Response, db: Session = Depends(get_db)):
    if settings.clerk_auth_enabled and not settings.clerk_legacy_auth_enabled:
        raise HTTPException(410, "Password login has moved to Clerk")
    key = body.email.strip().lower(); now = time.monotonic()
    _LOGIN_ATTEMPTS[key] = [stamp for stamp in _LOGIN_ATTEMPTS[key] if now - stamp < 300]
    if len(_LOGIN_ATTEMPTS[key]) >= 10:
        raise HTTPException(429, "Too many login attempts; try again later")
    u = db.scalar(select(m.User).where(func.lower(func.trim(m.User.email)) == normalize_email(body.email)))
    if not u or u.status != "ACTIVE" or temporary_expired(u) or not verify_password(body.password, u.password_hash):
        _LOGIN_ATTEMPTS[key].append(now)
        raise HTTPException(401, "Invalid email or password")
    _LOGIN_ATTEMPTS.pop(key, None)
    refresh = new_refresh_token(); csrf = new_csrf_token()
    sess = m.AuthSession(user_id=u.id, refresh_hash=token_hash(refresh),
                         expires_at=datetime.now(timezone.utc)+timedelta(days=settings.refresh_token_days))
    db.add(sess)
    u.last_login = datetime.now(timezone.utc)
    audit(db, u.id, "auth.login", "user", u.id)
    db.commit(); set_auth_cookies(response, u, refresh, csrf, sess.id)
    return {"user": user_out(u)}


@router.post("/auth/refresh", dependencies=[Depends(require_csrf)])
def refresh(request: Request, response: Response, db: Session = Depends(get_db)):
    if settings.clerk_auth_enabled and not settings.clerk_legacy_auth_enabled:
        raise HTTPException(410, "Legacy sessions are disabled")
    token = request.cookies.get("refresh_token")
    if not token:
        raise HTTPException(401, "Refresh required")
    sess = db.scalar(select(m.AuthSession).where(m.AuthSession.refresh_hash == token_hash(token)))
    if not sess or sess.expires_at.replace(tzinfo=timezone.utc) < datetime.now(timezone.utc):
        raise HTTPException(401, "Refresh expired")
    user = db.get(m.User, sess.user_id)
    if not user or user.status != "ACTIVE" or temporary_expired(user):
        raise HTTPException(401, "User unavailable")
    newr = new_refresh_token(); sess.refresh_hash = token_hash(newr)
    sess.expires_at = datetime.now(timezone.utc)+timedelta(days=settings.refresh_token_days)
    csrf = new_csrf_token(); db.commit(); set_auth_cookies(response, user, newr, csrf, sess.id)
    return {"user": user_out(user)}


@router.post("/auth/logout", dependencies=[Depends(require_csrf)])
def logout(request: Request, response: Response, db: Session = Depends(get_db)):
    token = request.cookies.get("refresh_token")
    if token:
        sess = db.scalar(select(m.AuthSession).where(m.AuthSession.refresh_hash == token_hash(token)))
        if sess:
            db.delete(sess); db.commit()
    for c in ["access_token", "refresh_token", "csrf_token"]:
        response.delete_cookie(c, path="/api/v1/auth" if c == "refresh_token" else "/")
    return {"ok": True}


@router.get("/auth/me")
def me(user: m.User = Depends(get_current_user)):
    return {"user": user_out(user)}


def require_quotation_access(user: m.User):
    if user.must_change_password or user.role not in {"ADMIN", "SUPER_ADMIN"}:
        raise HTTPException(403, "Quotation Studio access denied")
    # The studio exposes both workspaces through the same dashboard.
    ensure_workspace(user, "AUTOMATION")
    ensure_workspace(user, "LIGHTING")


@router.post("/auth/quotation-token", dependencies=[Depends(require_csrf)])
def quotation_token(request: Request, response: Response, db: Session = Depends(get_db)):
    user, session_id = validate_session_token(request.cookies.get("access_token"), db, require_session=True)
    require_quotation_access(user)
    response.headers["Cache-Control"] = "no-store"
    return {"token": create_access_token(user.id, user.auth_version, session_id, token_type="quotation")}


@router.get("/auth/quotation-session")
def quotation_session(request: Request, response: Response, db: Session = Depends(get_db)):
    scheme, _, token = request.headers.get("Authorization", "").partition(" ")
    user, _ = validate_session_token(
        token if scheme.lower() == "bearer" else None, db, token_type="quotation", require_session=True,
    )
    require_quotation_access(user)
    response.headers["Cache-Control"] = "no-store"
    return {"id": user.id, "email": user.email, "name": user.name, "role": user.role}


@router.get("/auth/quotation-page-session")
def quotation_page_session(request: Request, response: Response, db: Session = Depends(get_db)):
    user, _ = validate_session_token(request.cookies.get("access_token"), db, require_session=True)
    require_quotation_access(user)
    response.headers["Cache-Control"] = "no-store"
    return {"id": user.id, "email": user.email, "name": user.name, "role": user.role}


@router.patch("/auth/profile", dependencies=[Depends(require_csrf)])
def update_profile(body: ProfileUpdate, db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    name = body.name.strip()
    if not name:
        raise HTTPException(422, "Name is required")
    phone = body.phone.strip() if body.phone else None
    changes = {}
    if user.name != name:
        changes["name"] = {"from": user.name, "to": name}
        user.name = name
    if user.phone != phone:
        changes["phone"] = {"from": user.phone, "to": phone}
        user.phone = phone
    if changes:
        audit(db, user.id, "user.profile_updated", "user", user.id, changes)
        db.commit()
        db.refresh(user)
    return {"user": user_out(user)}


# ---------- dashboard ----------
def trend_data(db: Session, user: m.User, workspace: str, range_key: str):
    now = datetime.now(timezone.utc)
    if range_key == "3m":
        start = now - timedelta(days=91); bucket = "week"; count = 13
    elif range_key == "6m":
        start = now - timedelta(days=183); bucket = "month"; count = 6
    else:
        range_key = "30d"; start = now - timedelta(days=29); bucket = "day"; count = 30
    allowed = accessible_project_ids(db, user)
    iq = select(m.Inquiry).where(m.Inquiry.created_at >= start, m.Inquiry.workspace == workspace)
    qq = select(m.Quotation).where(m.Quotation.quotation_date >= start.date(), m.Quotation.workspace == workspace)
    oq = select(m.Order).where(m.Order.order_date >= start.date(), m.Order.workspace == workspace)
    if user.role not in ADMIN_ROLES:
        iq = iq.where(m.Inquiry.project_id.in_(allowed))
        qq = qq.where(m.Quotation.project_id.in_(allowed))
        oq = oq.where(m.Order.project_id.in_(allowed))
    inquiries = filter_records(db, user, db.scalars(iq).all()); quotes = filter_records(db, user, db.scalars(qq).all()); orders = filter_records(db, user, db.scalars(oq).all())
    quotes = [row for row in quotes if can_view_commercial(db, user, row.project_id)]
    orders = [row for row in orders if can_view_commercial(db, user, row.project_id)]

    rows = []
    if bucket == "day":
        for k in range(count):
            d = (start + timedelta(days=k)).date()
            rows.append({"key": d, "label": d.strftime("%b %d")})
        key_for = lambda d: d.date() if isinstance(d, datetime) else d
    elif bucket == "week":
        for k in range(count):
            s = (start + timedelta(days=k*7)).date()
            rows.append({"key": k, "start": s, "end": s+timedelta(days=6), "label": f"{s.strftime('%b %d')}"})
        def key_for(d):
            day = d.date() if isinstance(d, datetime) else d
            return max(0, min(count-1, (day-start.date()).days // 7))
    else:
        today = now.date()
        months = []
        y, mo = today.year, today.month
        for offset in reversed(range(count)):
            total = y*12 + (mo-1) - offset
            yy, mm = divmod(total, 12); mm += 1
            months.append((yy, mm))
        rows = [{"key": x, "label": date(x[0], x[1], 1).strftime("%b %Y")} for x in months]
        key_for = lambda d: ((d.date() if isinstance(d, datetime) else d).year, (d.date() if isinstance(d, datetime) else d).month)

    indexed = {r["key"]: {"label": r["label"], "inquiries": 0, "quotations": 0, "orders": 0} for r in rows}
    for obj, field, name in [(inquiries, "created_at", "inquiries"), (quotes, "quotation_date", "quotations"), (orders, "order_date", "orders")]:
        for x in obj:
            key = key_for(getattr(x, field))
            if key in indexed:
                indexed[key][name] += 1
    return range_key, [indexed[r["key"]] for r in rows]


@router.get("/dashboard")
def dashboard(workspace: str = Query("LIGHTING"), range: str = Query("30d"),
              db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    workspace = workspace.upper(); ensure_workspace(user, workspace)
    allowed = accessible_project_ids(db, user)
    iq = select(m.Inquiry).where(m.Inquiry.workspace == workspace)
    oq = select(m.Order).where(m.Order.workspace == workspace)
    qq = select(m.Quotation).where(m.Quotation.workspace == workspace)
    if user.role not in ADMIN_ROLES:
        iq = iq.where(m.Inquiry.project_id.in_(allowed)); oq = oq.where(m.Order.project_id.in_(allowed)); qq = qq.where(m.Quotation.project_id.in_(allowed))
    inquiries = filter_records(db, user, db.scalars(iq).all()); orders = filter_records(db, user, db.scalars(oq).all()); quotes = filter_records(db, user, db.scalars(qq).all())
    quotes = [row for row in quotes if can_view_commercial(db, user, row.project_id)]
    orders = [row for row in orders if can_view_commercial(db, user, row.project_id)]
    products = db.scalars(select(m.Product).where(m.Product.workspace == workspace)).all()
    alerts = [product_out(p) for p in products if stock_status(p) != "IN_STOCK"][:5] if user.role in ADMIN_ROLES else []
    customers = []
    if user.role in ADMIN_ROLES:
        recent_project_stmt = select(m.Project).where(m.Project.status != "ARCHIVED")
        if user.role == "ADMIN":
            recent_project_stmt = recent_project_stmt.where(m.Project.id.in_(allowed))
        recent_projects = [project for project in db.scalars(recent_project_stmt).all()
                           if workspace in (project.workspace_scope or [])]
        customer_ids = {project.customer_id for project in recent_projects}
        if customer_ids:
            customers = db.scalars(select(m.Customer).where(m.Customer.id.in_(customer_ids),
                m.Customer.status != "ARCHIVED").order_by(desc(m.Customer.created_at)).limit(5)).all()
    counts = {s: sum(1 for x in inquiries if x.status == s) for s in ["DRAFT", "IN_PROCESS", "QUOTED", "COMPLETED"]}
    range_key, trend = trend_data(db, user, workspace, range)
    return {"workspace": workspace, "range": range_key, "role": user.role,
            "kpis": {"orders": len(orders), "pending_orders": sum(1 for x in orders if x.status not in ["DELIVERED", "CANCELLED"]),
                     "delivered": sum(1 for x in orders if x.status == "DELIVERED"),
                     "open_inquiries": sum(1 for x in inquiries if x.status not in ["COMPLETED", "CANCELLED"]),
                     "active_quotations": sum(1 for x in quotes if x.status in ["DRAFT", "SENT"])},
            "inquiries": counts, "alerts": alerts,
            "recent_customers": [customer_out(c) for c in customers], "trend": trend}


# ---------- products ----------
@router.get("/categories")
def categories(workspace: str, db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    workspace = workspace.upper(); ensure_workspace(user, workspace)
    cats = db.scalars(select(m.Category).where(m.Category.workspace == workspace).order_by(m.Category.name)).all()
    return [{"id": c.id, "name": c.name, "workspace": c.workspace,
             "count": db.scalar(select(func.count()).select_from(m.Product).where(m.Product.category_id == c.id))} for c in cats]


@router.get("/products")
def products(workspace: str, category_id: str | None = None, q: str | None = None,
             db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    workspace = workspace.upper(); ensure_workspace(user, workspace)
    from .media_access import require_catalogue
    require_catalogue(db, user, workspace)
    stmt = select(m.Product).where(m.Product.workspace == workspace, m.Product.status == "ACTIVE")
    if category_id: stmt = stmt.where(m.Product.category_id == category_id)
    if q: stmt = stmt.where(or_(m.Product.name.ilike(f"%{q}%"), m.Product.sku.ilike(f"%{q}%")))
    return [product_out(p, include_price=user.role in ADMIN_ROLES) for p in db.scalars(stmt.order_by(m.Product.name)).all()]


@router.get("/products/{pid}")
def product_detail(pid: str, db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    p = db.get(m.Product, pid)
    if not p: raise HTTPException(404, "Product not found")
    ensure_workspace(user, p.workspace)
    from .media_access import catalogue_visible, project_product_visible
    if not catalogue_visible(db, user, p.workspace) and not project_product_visible(db, user, [p.id], p.workspace):
        raise HTTPException(403, "Product access denied")
    out = product_out(p, include_price=user.role in ADMIN_ROLES)
    if user.role in ADMIN_ROLES:
        out["movements"] = [{"id": x.id, "type": x.movement_type, "quantity": f(x.quantity),
                            "reason": x.reason, "created_at": iso(x.created_at)}
                           for x in db.scalars(select(m.InventoryMovement).where(
                               m.InventoryMovement.product_id == p.id).order_by(desc(m.InventoryMovement.created_at)).limit(10)).all()]
    return out


@router.post("/products", dependencies=[Depends(require_csrf)])
def add_product(body: ProductIn, db: Session = Depends(get_db), user: m.User = Depends(require_permission("products.create"))):
    admin_required(user); workspace = body.workspace.upper(); ensure_workspace(user, workspace)
    category = db.get(m.Category, body.category_id)
    if not category or category.workspace != workspace:
        raise HTTPException(422, "Category does not belong to the selected workspace")
    if db.scalar(select(m.Product.id).where(func.lower(m.Product.sku) == body.sku.lower())):
        raise HTTPException(409, "SKU already exists")
    family = db.get(m.ProductFamily, body.family_id) if body.family_id else None
    if body.family_id and (not family or family.workspace != workspace or family.category_id != category.id):
        raise HTTPException(422, "Product family does not belong to the selected workspace")
    if not family:
        if user.role!='SUPER_ADMIN': raise HTTPException(403,'Choose an existing family; only SUPER_ADMIN can create family templates')
        base = "-".join(part for part in "".join(ch.lower() if ch.isalnum() else " " for ch in body.name).split()) or "product"
        slug = base[:170]; suffix = 2
        while db.scalar(select(m.ProductFamily.id).where(m.ProductFamily.workspace == workspace, m.ProductFamily.slug == slug)):
            slug = f"{base[:160]}-{suffix}"; suffix += 1
        family = m.ProductFamily(workspace=workspace, category_id=body.category_id, name=body.name,
                                 slug=slug, brand=body.brand, short_description=body.description,
                                 full_description=body.description, features=[], applications=[])
        db.add(family); db.flush()
    data = body.model_dump(exclude={"workspace", "family_id", "variant_name"})
    for field in ("description", "full_description", "installation_summary", "care_guide", "warranty_summary", "internal_notes"):
        value = data.get(field)
        if value and re.search(r"<\s*(script|iframe|object|embed)|on\w+\s*=|javascript:", value, re.I):
            raise HTTPException(422, "Unsafe product content is not allowed")
        if isinstance(value, str): data[field] = value.strip()
    p = m.Product(**data, workspace=workspace, family_id=family.id,
                  variant_name=body.variant_name or body.name, images=[])
    db.add(p); db.flush()
    from .catalogue_service import attach_legacy_model
    attach_legacy_model(db, p)
    now = datetime.now(timezone.utc)
    for field, price_type in {"cost": "COST", "price": "BASE", "mrp_price": "MRP", "project_price": "PROJECT", "dealer_price": "DEALER", "reseller_price": "RESELLER"}.items():
        amount = getattr(body, field)
        if amount is not None:
            db.add(m.ProductPriceHistory(product_id=p.id, price_type=price_type, amount=amount,
                currency=body.currency, effective_from=now,
                status="APPROVED" if body.pricing_status == "APPROVED" else "DRAFT",
                approved_by=user.id if body.pricing_status == "APPROVED" else None, created_by=user.id))
    db.add(m.InventoryMovement(product_id=p.id, movement_type="OPENING", quantity=p.on_hand,
                               reason="Opening stock", created_by=user.id))
    audit(db, user.id, "product.created", "product", p.id); db.commit(); db.refresh(p)
    return product_out(p)


@router.post("/products/{pid}/stock", dependencies=[Depends(require_csrf)])
def adjust_stock(pid: str, body: StockIn, db: Session = Depends(get_db), user: m.User = Depends(require_permission("inventory.adjust"))):
    admin_required(user)
    p = db.get(m.Product, pid)
    if not p: raise HTTPException(404, "Product not found")
    p.on_hand = Decimal(p.on_hand or 0)+body.quantity
    if p.on_hand < 0: raise HTTPException(422, "Stock cannot become negative")
    db.add(m.InventoryMovement(product_id=p.id, movement_type="ADJUSTMENT", quantity=body.quantity,
                               reason=body.reason, created_by=user.id))
    audit(db, user.id, "inventory.adjusted", "product", p.id, {"quantity": float(body.quantity)})
    db.commit(); return product_out(p)


# ---------- customers/projects ----------
@router.get("/customers")
def customers(q: str | None = None, status_filter: str | None = Query(None, alias="status"),
              workspace: str | None = None,
              page: int = Query(1, ge=1), page_size: int = Query(100, ge=1, le=200),
              db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    if user.role not in ADMIN_ROLES:
        return []
    active_workspace = (workspace or getattr(user, "_active_workspace", None) or "").upper() or None
    if active_workspace:
        ensure_workspace(user, active_workspace)
    stmt = select(m.Customer)
    if status_filter:
        stmt = stmt.where(m.Customer.status == status_filter.upper())
    else:
        stmt = stmt.where(m.Customer.status != "ARCHIVED")
    if user.role == "ADMIN":
        stmt = stmt.where(or_(
            m.Customer.created_by_id == user.id,
            m.Customer.id.in_(select(m.Project.customer_id).where(m.Project.owner_id == user.id)),
        ))
    rows = db.scalars(stmt.order_by(m.Customer.company_name)).all()
    result = []
    search_term = q.strip().lower() if q else None
    for customer in rows:
        project_stmt = select(m.Project).where(m.Project.customer_id == customer.id, m.Project.status != "ARCHIVED")
        if user.role == "ADMIN": project_stmt = project_stmt.where(m.Project.id.in_(accessible_project_ids(db, user)))
        projects = db.scalars(project_stmt).all()
        if active_workspace:
            projects = [project for project in projects if active_workspace in (project.workspace_scope or [])]
        # A directory card represents an existing project relationship.
        # Once the last project is archived/deleted, the card disappears.
        if not projects:
            continue
        if search_term:
            values = [customer.company_name, customer.contact_person, customer.phone,
                      customer.email, customer.gstin, customer.city,
                      *[value for project in projects for value in (project.name, project.city)]]
            if not any(search_term in str(value).lower() for value in values if value):
                continue
        timestamps = [value for value in [customer.updated_at, customer.created_at,
                                           *[project.updated_at for project in projects]] if value]
        latest = max(timestamps) if timestamps else None
        result.append({**customer_out(customer), "project_count": len(projects),
                       "active_project_count": sum(1 for project in projects if project.status == "ACTIVE"),
                       "last_activity": iso(latest)})
    start = (page - 1) * page_size
    return result[start:start + page_size]


@router.get("/customers/{cid}")
def customer_detail(cid: str, workspace: str | None = None,
                    db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    c = db.get(m.Customer, cid)
    if not c: raise HTTPException(404, "Customer not found")
    active_workspace = (workspace or getattr(user, "_active_workspace", None) or "").upper() or None
    if active_workspace:
        ensure_workspace(user, active_workspace)
    project_stmt = select(m.Project).where(m.Project.customer_id == c.id, m.Project.status != "ARCHIVED").order_by(m.Project.name)
    if user.role != "SUPER_ADMIN": project_stmt = project_stmt.where(m.Project.id.in_(accessible_project_ids(db, user)))
    projects = db.scalars(project_stmt).all()
    if active_workspace:
        projects = [project for project in projects if active_workspace in (project.workspace_scope or [])]
    if user.role == "ADMIN" and not can_manage_customer(db, user, c.id):
        raise HTTPException(403, "Customer belongs to another administrator")
    if user.role not in ADMIN_ROLES:
        allowed = accessible_project_ids(db, user)
        projects = [p for p in projects if p.id in allowed]
        if not projects: raise HTTPException(403, "Customer is not assigned to you")
    elif active_workspace and not projects:
        raise HTTPException(404, "Customer has no projects in this application")
    pids = {p.id for p in projects}
    inquiries = db.scalars(select(m.Inquiry).where(m.Inquiry.project_id.in_(pids)).order_by(desc(m.Inquiry.created_at))).all() if pids else []
    quotations = db.scalars(select(m.Quotation).where(m.Quotation.project_id.in_(pids)).order_by(desc(m.Quotation.quotation_date))).all() if pids else []
    orders = db.scalars(select(m.Order).where(m.Order.project_id.in_(pids)).order_by(desc(m.Order.order_date))).all() if pids else []
    invoices = db.scalars(select(m.Invoice).where(m.Invoice.project_id.in_(pids)).order_by(desc(m.Invoice.invoice_date))).all() if pids else []
    if active_workspace:
        inquiries = [row for row in inquiries if row.workspace == active_workspace]
        quotations = [row for row in quotations if row.workspace == active_workspace]
        orders = [row for row in orders if row.workspace == active_workspace]
        invoices = [row for row in invoices if row.workspace == active_workspace]
    inquiries = filter_records(db, user, inquiries)
    quotations = [row for row in filter_records(db, user, quotations) if can_view_commercial(db, user, row.project_id)]
    orders = [row for row in filter_records(db, user, orders) if can_view_commercial(db, user, row.project_id)]
    invoices = [row for row in filter_records(db, user, invoices) if can_view_commercial(db, user, row.project_id)]
    project_cards = []
    for p in projects:
        building_scope = membership_scope(db, user, p.id)
        structure = project_structure(db, p.id, include_price=False, building_id=building_scope,
                                      workspace=active_workspace,
                                      user_workspace_filter=membership_workspaces(db, user, p.id))
        buildings_count = len(structure)
        floors = sum(len(b["floors"]) for b in structure)
        rooms = sum(len(fl["rooms"]) for b in structure for fl in b["floors"])
        users_count = db.scalar(select(func.count(m.ProjectUser.id)).where(m.ProjectUser.project_id == p.id,
            m.ProjectUser.status == "ACTIVE", m.ProjectUser.building_id == building_scope if building_scope else True)) or 0
        product_quantity = sum(room["product_quantity"] for b in structure for fl in b["floors"] for room in fl["rooms"])
        project_cards.append({**project_basic(p), "partner": partner_out(p.partner), "buildings": buildings_count,
                              "floors": floors, "rooms": rooms, "product_quantity": f(product_quantity),
                              "users": users_count,
                              "inquiries": sum(1 for x in inquiries if x.project_id == p.id),
                              "quotations": sum(1 for x in quotations if x.project_id == p.id),
                              "orders": sum(1 for x in orders if x.project_id == p.id),
                              "invoices": sum(1 for x in invoices if (x.project_id or (x.order.project_id if x.order else None)) == p.id)})
    building_count = sum(x["buildings"] for x in project_cards)
    floor_count = sum(x["floors"] for x in project_cards)
    room_count = sum(x["rooms"] for x in project_cards)
    visible_user_ids = set()
    for p in projects:
        scope = membership_scope(db, user, p.id)
        visible_user_ids.update(db.scalars(select(m.ProjectUser.user_id).where(m.ProjectUser.project_id == p.id,
            m.ProjectUser.status == "ACTIVE", m.ProjectUser.building_id == scope if scope else True)).all())
    user_count = len(visible_user_ids)
    outstanding = sum((Decimal(inv.grand_total) for inv in invoices if inv.status not in {"PAID", "CANCELLED"}
                       and can_view_prices(db, user, inv.project_id)), Decimal("0"))
    activity_rows = db.scalars(select(m.AuditLog).where(or_(
        (m.AuditLog.entity_type == "customer") & (m.AuditLog.entity_id == c.id),
        (m.AuditLog.entity_type == "project") & (m.AuditLog.entity_id.in_(pids)) if pids else False,
    )).order_by(desc(m.AuditLog.created_at)).limit(20)).all() if user.role in ADMIN_ROLES else []
    actors = {u.id: u.name for u in db.scalars(select(m.User).where(m.User.id.in_({row.actor_id for row in activity_rows if row.actor_id}))).all()} if activity_rows else {}
    return {"customer": customer_out(c), "projects": project_cards,
            "summary": {"projects": len(projects), "active_projects": sum(1 for p in projects if p.status == "ACTIVE"),
                        "buildings": building_count, "floors": floor_count, "rooms": room_count,
                        "users": int(user_count or 0), "inquiries": len(inquiries),
                        "quotations": len(quotations), "orders": len(orders), "invoices": len(invoices),
                        "outstanding": f(outstanding)},
            "inquiries": [inquiry_out(i, user, db) for i in inquiries],
            "quotations": [quote_out(q, db, False, can_view_prices(db, user, q.project_id)) for q in quotations],
            "orders": [order_out(o, db, False, can_view_prices(db, user, o.project_id)) for o in orders],
            "invoices": [invoice_out(i, db, can_view_prices(db, user, i.project_id)) for i in invoices],
            "activity": [{"id": row.id, "actor": actors.get(row.actor_id, "System"),
                          "action": row.action, "entity_type": row.entity_type,
                          "entity_id": row.entity_id, "created_at": iso(row.created_at)} for row in activity_rows]}


@router.post("/customers", dependencies=[Depends(require_csrf)])
def add_customer(body: CustomerIn, db: Session = Depends(get_db), user: m.User = Depends(require_permission("customers.create"))):
    admin_required(user)
    c = m.Customer(**body.model_dump(), created_by_id=user.id); db.add(c); db.flush()
    audit(db, user.id, "customer.created", "customer", c.id); db.commit(); return customer_out(c)


@router.get("/projects")
def projects(workspace: str | None = None, all_workspaces: bool = False,
             db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    show_all = all_workspaces and user.role in ADMIN_ROLES
    w = None if show_all else (workspace or getattr(user, "_active_workspace", None) or "").upper() or None
    if w: ensure_workspace(user, w)
    stmt = select(m.Project).where(m.Project.status != "ARCHIVED").order_by(m.Project.name)
    if user.role != "SUPER_ADMIN":
        stmt = stmt.where(m.Project.owner_id == user.id) if show_all and user.role == "ADMIN" else stmt.where(m.Project.id.in_(accessible_project_ids(db, user)))
    rows = db.scalars(stmt).all()
    if w: rows = [p for p in rows if w in (p.workspace_scope or [])]
    if user.role == "ADMIN": rows = [p for p in rows if p.owner_id == user.id]
    if user.role not in ADMIN_ROLES:
        allowed = accessible_project_ids(db, user); rows = [p for p in rows if p.id in allowed and set(p.workspace_scope or []).intersection(user.workspaces or [])]
        rows = [p for p in rows if not w or not (membership := db.scalar(select(m.ProjectUser).where(m.ProjectUser.project_id == p.id, m.ProjectUser.user_id == user.id))) or membership.workspace_scope is None or w in membership.workspace_scope]
    rows = [p for p in rows if user.role in ADMIN_ROLES or set(p.workspace_scope or []).intersection(membership_workspaces(db, user, p.id) or set())]
    out = []
    for p in rows:
        out.append({**project_basic(p), "customer": customer_out(p.customer), "partner": partner_out(p.partner),
                    "expected_completion": iso(p.expected_completion),
                    "buildings": len([b for b in db.scalars(select(m.Building).where(m.Building.project_id == p.id, m.Building.status == "ACTIVE")) if not membership_scope(db, user, p.id) or b.id == membership_scope(db, user, p.id)])})
    return out


@router.get("/projects/{pid}")
def project_detail(pid: str, workspace: str | None = None, db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    p = db.get(m.Project, pid)
    if not p: raise HTTPException(404, "Project not found")
    ensure_project_access(db, user, pid)
    show_prices = can_view_prices(db, user, pid)
    show_commercial = can_view_commercial(db, user, pid)
    active = (workspace or getattr(user, "_active_workspace", None) or "").upper() or None
    if active: ensure_workspace(user, active)
    scoped_building = None if user.role in ADMIN_ROLES else db.scalar(select(m.ProjectUser.building_id).where(
        m.ProjectUser.project_id == pid, m.ProjectUser.user_id == user.id, m.ProjectUser.status == "ACTIVE"))
    structure = project_structure(db, pid, include_price=show_prices, workspace=active, building_id=scoped_building, user_workspace_filter=membership_workspaces(db, user, pid))
    project_users = db.scalars(select(m.ProjectUser).where(m.ProjectUser.project_id == pid).order_by(m.ProjectUser.created_at)).all()
    inquiries = db.scalars(select(m.Inquiry).where(m.Inquiry.project_id == pid).order_by(desc(m.Inquiry.created_at))).all()
    quotations = db.scalars(select(m.Quotation).where(m.Quotation.project_id == pid).order_by(desc(m.Quotation.quotation_date))).all()
    orders = db.scalars(select(m.Order).where(m.Order.project_id == pid).order_by(desc(m.Order.order_date))).all()
    invoices = db.scalars(select(m.Invoice).where(m.Invoice.project_id == pid).order_by(desc(m.Invoice.invoice_date))).all()
    if scoped_building:
        inquiries = [row for row in inquiries if row.building_id == scoped_building]
        quotations = [row for row in quotations if row.building_id == scoped_building]
        orders = [row for row in orders if row.building_id == scoped_building]
        invoices = [row for row in invoices if row.building_id == scoped_building]
    if active:
        inquiries = [row for row in inquiries if row.workspace == active]
        quotations = [row for row in quotations if row.workspace == active]
        orders = [row for row in orders if row.workspace == active]
        invoices = [row for row in invoices if row.workspace == active]
    if not invoices:
        order_ids = [o.id for o in orders]
        invoices = db.scalars(select(m.Invoice).where(m.Invoice.order_id.in_(order_ids)).order_by(desc(m.Invoice.invoice_date))).all() if order_ids else []
    inquiries = filter_records(db, user, inquiries)
    quotations = filter_records(db, user, quotations)
    orders = filter_records(db, user, orders)
    invoices = filter_records(db, user, invoices)
    rooms = sum(len(fl["rooms"]) for b in structure for fl in b["floors"])
    floors = sum(len(b["floors"]) for b in structure)
    product_qty = sum(room["product_quantity"] for b in structure for fl in b["floors"] for room in fl["rooms"])
    unique_products = len({item["product"]["id"] for b in structure for fl in b["floors"] for room in fl["rooms"] for item in room["requirements"]})
    main_boards = sum(b.get("main_board_count", 0) for b in structure)
    return {"permissions": sorted(project_permissions(db, user, pid)), "project": project_basic(p), "customer": customer_out(p.customer), "partner": partner_out(p.partner),
            "stats": {"buildings": len(structure), "floors": floors, "rooms": rooms,
                      "main_boards": main_boards, "users": len([x for x in project_users if x.status == "ACTIVE"]),
                      "products": product_qty, "unique_products": unique_products}, "buildings": structure,
            "users": [project_user_out(x) for x in project_users] if user.role in ADMIN_ROLES else [],
            "inquiries": [inquiry_out(x, user, db) for x in inquiries],
            "quotations": [quote_out(x, db, False, show_prices) for x in quotations] if show_commercial else [],
            "orders": [order_out(x, db, False, show_prices) for x in orders] if show_commercial else [],
            "invoices": [invoice_out(x, db, show_prices) for x in invoices] if show_commercial else [],
            "activity": activity_for(db, "project", p.id) if user.role in ADMIN_ROLES else []}


@router.get("/projects/{pid}/structure")
def get_project_structure(pid: str, db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    if not db.get(m.Project, pid): raise HTTPException(404, "Project not found")
    ensure_project_access(db, user, pid)
    scoped_building = None if user.role in ADMIN_ROLES else db.scalar(select(m.ProjectUser.building_id).where(
        m.ProjectUser.project_id == pid, m.ProjectUser.user_id == user.id, m.ProjectUser.status == "ACTIVE"))
    return project_structure(db, pid, include_price=user.role in ADMIN_ROLES, building_id=scoped_building, user_workspace_filter=membership_workspaces(db, user, pid))


@router.get("/projects/{pid}/users")
def get_project_users(pid: str, db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    admin_required(user)
    if not db.get(m.Project, pid): raise HTTPException(404, "Project not found")
    ensure_project_access(db, user, pid)
    return [project_user_out(x) for x in db.scalars(select(m.ProjectUser).where(m.ProjectUser.project_id == pid)).all()]


@router.post("/projects/{pid}/users", dependencies=[Depends(require_csrf)])
def add_project_user(pid: str, body: ProjectUserIn, db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    from .onboarding import assign_access
    admin_required(user)
    project = db.get(m.Project, pid)
    if not project: raise HTTPException(404, "Project not found")
    ensure_project_access(db, user, pid)
    return assign_access(db, user, project, body.model_dump())


@router.patch("/projects/{pid}/users/{uid}", dependencies=[Depends(require_csrf)])
def update_project_user(pid: str, uid: str, body: ProjectUserUpdate, db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    admin_required(user)
    ensure_project_access(db, user, pid)
    pu = db.scalar(select(m.ProjectUser).where(m.ProjectUser.project_id == pid, m.ProjectUser.user_id == uid))
    if not pu: raise HTTPException(404, "Project user assignment not found")
    if body.application_access is not None:
        applications = sorted(set(body.application_access))
        if not applications or not set(applications).issubset(set(pu.project.workspace_scope or [])):
            raise HTTPException(422, "Choose applications within this project")
        for application in applications: ensure_workspace(user, application)
        pu.workspace_scope = applications
        pu.user.workspaces = sorted(set(pu.user.workspaces or []) | set(applications))
    if body.role is not None:
        if body.role.upper() not in {"CUSTOMER", "PROJECT_USER", "USER"}: raise HTTPException(422, "Invalid project access role")
        pu.role = body.role.upper()
    if body.status is not None:
        if body.status.upper() not in {"ACTIVE", "SUSPENDED"}: raise HTTPException(422, "Membership status must be ACTIVE or SUSPENDED")
        pu.status = body.status.upper()
    if body.name is not None: pu.user.name = body.name
    if body.phone is not None: pu.user.phone = body.phone
    if body.permissions is not None:
        from .onboarding import validate_permissions
        pu.permissions = validate_permissions(body.permissions)
    if "building_id" in body.model_fields_set:
        if body.building_id:
            building = db.get(m.Building, body.building_id)
            if not building or building.project_id != pid: raise HTTPException(422, "Building does not belong to this project")
        pu.building_id = body.building_id
    audit(db, user.id, "project.user_updated", "project", pid, {"user_id": uid, "status": pu.status})
    db.commit(); return project_user_out(pu)


@router.delete("/projects/{pid}/users/{uid}", dependencies=[Depends(require_csrf)])
def remove_project_user(pid: str, uid: str, db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    admin_required(user)
    ensure_project_access(db, user, pid)
    pu = db.scalar(select(m.ProjectUser).where(m.ProjectUser.project_id == pid, m.ProjectUser.user_id == uid))
    if not pu: raise HTTPException(404, "Project user assignment not found")
    pu.status = "SUSPENDED"; audit(db, user.id, "project.user_suspended", "project", pid, {"user_id": uid}); db.commit()
    return {"ok": True}


def scoped_project_rows(db: Session, user: m.User, pid: str):
    if not db.get(m.Project, pid): raise HTTPException(404, "Project not found")
    ensure_project_access(db, user, pid)


@router.get("/projects/{pid}/inquiries")
def project_inquiries(pid: str, db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    scoped_project_rows(db, user, pid)
    return [inquiry_out(x, user, db) for x in filter_records(db, user, db.scalars(select(m.Inquiry).where(m.Inquiry.project_id == pid).order_by(desc(m.Inquiry.created_at))).all())]


@router.get("/projects/{pid}/quotations")
def project_quotations(pid: str, db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    scoped_project_rows(db, user, pid)
    if not can_view_commercial(db, user, pid):
        raise HTTPException(403, "Commercial document permission is required")
    show_prices = can_view_prices(db, user, pid)
    return [quote_out(x, db, False, show_prices) for x in filter_records(db, user, db.scalars(select(m.Quotation).where(m.Quotation.project_id == pid).order_by(desc(m.Quotation.quotation_date))).all())]


@router.get("/projects/{pid}/orders")
def project_orders(pid: str, db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    scoped_project_rows(db, user, pid)
    if not can_view_commercial(db, user, pid):
        raise HTTPException(403, "Commercial document permission is required")
    show_prices = can_view_prices(db, user, pid)
    return [order_out(x, db, False, show_prices) for x in filter_records(db, user, db.scalars(select(m.Order).where(m.Order.project_id == pid).order_by(desc(m.Order.order_date))).all())]


@router.get("/projects/{pid}/invoices")
def project_invoices(pid: str, db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    scoped_project_rows(db, user, pid)
    if not can_view_commercial(db, user, pid):
        raise HTTPException(403, "Commercial document permission is required")
    rows = db.scalars(select(m.Invoice).where(m.Invoice.project_id == pid).order_by(desc(m.Invoice.invoice_date))).all()
    if not rows:
        order_ids = db.scalars(select(m.Order.id).where(m.Order.project_id == pid)).all()
        rows = db.scalars(select(m.Invoice).where(m.Invoice.order_id.in_(order_ids)).order_by(desc(m.Invoice.invoice_date))).all() if order_ids else []
    return [invoice_out(x, db, can_view_prices(db, user, pid)) for x in filter_records(db, user, rows)]


# ---------- inquiry structure helpers ----------
def resolve_customer(db: Session, actor: m.User, body_customer_id: str | None, body_customer: CustomerIn | None) -> m.Customer:
    if body_customer_id:
        c = db.get(m.Customer, body_customer_id)
        if not c: raise HTTPException(404, "Customer not found")
        if actor.role == "ADMIN" and not can_manage_customer(db, actor, c.id):
            raise HTTPException(403, "Customer belongs to another administrator")
        return c
    if not body_customer:
        raise HTTPException(422, "Select an existing customer or provide a new customer")
    existing = None
    if body_customer.email:
        existing = db.scalar(select(m.Customer).where(func.lower(m.Customer.email) == body_customer.email.lower()))
    if existing:
        if actor.role == "ADMIN" and not can_manage_customer(db, actor, existing.id):
            raise HTTPException(403, "A customer with this email belongs to another administrator")
        return existing
    c = m.Customer(**body_customer.model_dump(), created_by_id=actor.id); db.add(c); db.flush(); return c


def normalize_floors(body: InquiryCreate) -> list[FloorIn]:
    if body.floors_data:
        return body.floors_data
    count = body.floors or 1
    room_names = body.room_names or ["Reception"]
    floors = [FloorIn(name="Ground Floor" if i == 0 else f"Floor {i}", rooms=[RoomIn(name=x) for x in room_names]) for i in range(count)]
    # Translate legacy bulk requirements deterministically.
    for raw in body.requirements or []:
        product_id = raw.get("product_id"); qty = raw.get("quantity", 1); note = raw.get("notes")
        source_floor = int(raw.get("floor_index", 0)); source_room = raw.get("room_name") or room_names[0]
        targets: list[tuple[int, str]] = []
        if raw.get("apply_all_rooms"):
            targets = [(fi, rn) for fi in range(count) for rn in room_names]
        elif raw.get("apply_all_floors"):
            targets = [(fi, source_room) for fi in range(count)]
        else:
            targets = [(source_floor, source_room)]
        for fi, rn in targets:
            if 0 <= fi < len(floors):
                room = next((r for r in floors[fi].rooms if r.name == rn), None)
                if room and product_id:
                    room.requirements.append(RequirementIn(product_id=product_id, quantity=qty, notes=note))
    return floors


def update_project_structure(db: Session, project: m.Project, inquiry: m.Inquiry, building_id: str | None,
                             building_name: str, floors_data: list[FloorIn], actor_id: str):
    """Merge an inquiry scope into shared structure without deleting historical rows."""
    # Navigating backwards in the edit wizard can briefly retain the same persisted
    # floor or room more than once. Coalesce those entries before replacing unique rows.
    normalized_floors: list[FloorIn] = []
    floor_index: dict[str, FloorIn] = {}
    room_index: dict[tuple[str, str], RoomIn] = {}
    for incoming_floor in floors_data:
        floor_key = f"id:{incoming_floor.id}" if incoming_floor.id else f"name:{incoming_floor.name.strip().lower()}"
        floor = floor_index.get(floor_key)
        if not floor:
            floor = incoming_floor.model_copy(deep=True)
            floor.rooms = []
            floor_index[floor_key] = floor
            normalized_floors.append(floor)
        for incoming_room in incoming_floor.rooms:
            room_key = f"id:{incoming_room.id}" if incoming_room.id else f"name:{incoming_room.name.strip().lower()}"
            indexed_key = ("persisted", room_key) if incoming_room.id else (floor_key, room_key)
            room = room_index.get(indexed_key)
            if not room:
                room = incoming_room.model_copy(deep=True)
                room_index[indexed_key] = room
                floor.rooms.append(room)
                continue
            requirements = {item.product_id: item.model_copy(deep=True) for item in room.requirements}
            for item in incoming_room.requirements:
                requirements[item.product_id] = item.model_copy(deep=True)
            room.requirements = list(requirements.values())
            room.name = incoming_room.name
            room.room_type = incoming_room.room_type
            room.area = incoming_room.area
            room.occupancy = incoming_room.occupancy
            room.notes = incoming_room.notes
            room.parent_room_id = incoming_room.parent_room_id
            room.parent_key = incoming_room.parent_key
    floors_data = normalized_floors
    if building_id:
        building = db.get(m.Building, building_id)
        if not building or building.project_id != project.id:
            raise HTTPException(422, "Selected building does not belong to the selected project")
    else:
        duplicate = db.scalar(select(m.Building).where(
            m.Building.project_id == project.id,
            func.lower(m.Building.name) == (building_name or "Tower A").strip().lower(),
            m.Building.status == "ACTIVE",
        ))
        if duplicate:
            raise HTTPException(409, "A building with this name already exists; select the existing building")
        next_sort = db.scalar(select(func.max(m.Building.sort_order)).where(m.Building.project_id == project.id)) or -1
        building = m.Building(project_id=project.id, name=(building_name or "Tower A").strip(),
                              planned_floors=len(floors_data), sort_order=next_sort + 1)
        db.add(building); db.flush()
    building.planned_floors = max(building.planned_floors or 0, len(floors_data))
    db.execute(delete(m.RoomRequirement).where(m.RoomRequirement.inquiry_id == inquiry.id))
    # RoomProduct is the authoritative current project configuration. RoomRequirement
    # remains the inquiry snapshot used to generate that inquiry's commercial BOQ.
    db.execute(delete(m.RoomProduct).where(m.RoomProduct.linked_inquiry_id == inquiry.id))
    db.flush()
    workspaces: set[str] = set()
    for fi, fin in enumerate(floors_data):
        fl = db.get(m.Floor, fin.id) if fin.id else None
        if fl and fl.building_id != building.id:
            raise HTTPException(422, "Selected floor does not belong to the selected building")
        if not fl:
            fl = db.scalar(select(m.Floor).where(
                m.Floor.building_id == building.id,
                func.lower(m.Floor.name) == fin.name.strip().lower(),
                m.Floor.status == "ACTIVE",
            ))
        if not fl:
            fl = m.Floor(building_id=building.id, name=fin.name.strip(), sort_order=fi)
            db.add(fl); db.flush()
        else:
            fl.name = fin.name.strip(); fl.sort_order = fi; fl.status = "ACTIVE"
        saved_rooms_by_key: dict[str, m.Room] = {}
        for ri, rin in enumerate(fin.rooms):
            room = db.get(m.Room, rin.id) if rin.id else None
            if room and room.floor_id != fl.id:
                raise HTTPException(422, "Selected room does not belong to the selected floor")
            if not room:
                room = db.scalar(select(m.Room).where(
                    m.Room.floor_id == fl.id,
                    func.lower(m.Room.name) == rin.name.strip().lower(),
                    m.Room.status == "ACTIVE",
                ))
            if not room:
                room = m.Room(floor_id=fl.id, name=rin.name.strip(), sort_order=ri)
                db.add(room); db.flush()
            parent = None
            if rin.parent_room_id:
                parent = db.get(m.Room, rin.parent_room_id)
            elif rin.parent_key:
                parent = saved_rooms_by_key.get(rin.parent_key)
            if parent and (parent.floor_id != fl.id or parent.id == room.id or parent.parent_room_id):
                raise HTTPException(422, f"Invalid parent room for {rin.name}")
            if (rin.parent_room_id or rin.parent_key) and not parent:
                raise HTTPException(422, f"Parent room for {rin.name} was not found")
            room.name = rin.name.strip(); room.room_type = rin.room_type; room.area = rin.area
            room.occupancy = rin.occupancy; room.notes = rin.notes; room.sort_order = ri; room.status = "ACTIVE"
            room.parent_room_id = parent.id if parent else None
            saved_rooms_by_key[rin.key or rin.id or room.id] = room
            current_products = db.scalars(select(m.RoomProduct).join(m.Product).where(
                m.RoomProduct.room_id == room.id,
                m.Product.workspace == inquiry.workspace,
            )).all()
            for current_product in current_products:
                db.delete(current_product)
            # Apply removals before looking up/recreating the room selections. Without
            # this flush, PostgreSQL can see both the old and new rows in one unit of
            # work and reject the replacement on (room_id, product_id).
            db.flush()
            merged: dict[str, RequirementIn] = {}
            for req in rin.requirements:
                p = db.get(m.Product, req.product_id)
                if not p or p.status != "ACTIVE": raise HTTPException(422, f"Invalid product: {req.product_id}")
                if p.workspace != inquiry.workspace:
                    raise HTTPException(422, f"{p.workspace.title()} product cannot be added to a {inquiry.workspace.title()} inquiry")
                workspaces.add(p.workspace)
                if req.product_id in merged:
                    merged[req.product_id].quantity += req.quantity
                else:
                    merged[req.product_id] = req.model_copy(deep=True)
            for req in merged.values():
                p = db.get(m.Product, req.product_id)
                db.add(m.RoomRequirement(inquiry_id=inquiry.id, room_id=room.id, product_id=p.id,
                                         quantity=req.quantity, unit=p.unit, notes=req.notes))
                configured = db.scalar(select(m.RoomProduct).where(
                    m.RoomProduct.room_id == room.id, m.RoomProduct.product_id == p.id
                ))
                if configured:
                    configured.project_id = project.id; configured.building_id = building.id
                    configured.floor_id = fl.id; configured.quantity = req.quantity
                    configured.unit = p.unit; configured.notes = req.notes
                    configured.approval_status = "ADDED"; configured.source = "INQUIRY"
                    configured.linked_inquiry_id = inquiry.id; configured.updated_by = actor_id
                else:
                    db.add(m.RoomProduct(project_id=project.id, building_id=building.id, floor_id=fl.id,
                                         room_id=room.id, product_id=p.id, quantity=req.quantity,
                                         unit=p.unit, notes=req.notes, approval_status="ADDED",
                                         source="INQUIRY", linked_inquiry_id=inquiry.id,
                                         created_by=actor_id, updated_by=actor_id))
    inquiry.workspace_scope = [inquiry.workspace]
    project.workspace_scope = sorted(set(project.workspace_scope or []) | set(inquiry.workspace_scope or []))
    audit(db, actor_id, "project.structure_merged", "inquiry", inquiry.id,
          {"building_id": building.id, "floors": len(floors_data),
           "rooms": sum(len(x.rooms) for x in floors_data)})
    return building


# ---------- inquiries ----------
@router.get("/inquiries")
def inquiries(workspace: str | None = None, status_filter: str | None = Query(None, alias="status"),
              db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    stmt = select(m.Inquiry)
    workspace = workspace or getattr(user, "_active_workspace", None)
    if workspace:
        w = workspace.upper(); ensure_workspace(user, w); stmt = stmt.where(m.Inquiry.workspace == w)
    if user.role not in ADMIN_ROLES:
        stmt = stmt.where(m.Inquiry.project_id.in_(accessible_project_ids(db, user)))
    if status_filter: stmt = stmt.where(m.Inquiry.status == status_filter.upper())
    return [inquiry_out(i, user, db) for i in filter_records(db, user, db.scalars(stmt.order_by(desc(m.Inquiry.created_at))).all())]


@router.get("/inquiries/{iid}")
def inquiry_detail(iid: str, db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    i = db.get(m.Inquiry, iid)
    if not i: raise HTTPException(404, "Inquiry not found")
    ensure_workspace(user, i.workspace)
    ensure_record_access(db, user, i)
    ensure_project_access(db, user, i.project_id)
    out = inquiry_out(i, user, db)
    out["permissions"] = sorted(project_permissions(db, user, i.project_id))
    out["structure"] = project_structure(db, i.project_id, i.id, include_price=can_view_prices(db, user, i.project_id), workspace=i.workspace, building_id=membership_scope(db, user, i.project_id), user_workspace_filter=membership_workspaces(db, user, i.project_id))
    out["boq"] = []
    for row in boq_rows(db, iid):
        value = {**row, "quantity": f(row["quantity"])}
        if can_view_prices(db, user, i.project_id):
            value.update({"rate": f(row["rate"]), "tax_rate": f(row["tax_rate"])})
        else:
            for key in ("rate", "tax_rate", "line_subtotal", "tax_amount", "line_total"): value.pop(key, None)
        if user.role not in ADMIN_ROLES: value.pop("pricing_explanation", None)
        out["boq"].append(value)
    out["partner"] = partner_out(i.project.partner)
    q = db.scalar(select(m.Quotation).where(m.Quotation.inquiry_id == iid).order_by(desc(m.Quotation.quotation_date)).limit(1))
    out["quotation"] = quote_out(q, db, False, can_view_prices(db, user, i.project_id)) if q and can_view_commercial(db, user, i.project_id) else None
    out["activity"] = activity_for(db, "inquiry", i.id) if user.role in ADMIN_ROLES else []
    return out


@router.post("/inquiries", dependencies=[Depends(require_csrf)])
def create_inquiry(body: InquiryCreate, db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    admin_required(user)
    workspace = body.workspace.upper(); ensure_workspace(user, workspace)
    try:
        customer_key = body.customer_id or (
            normalize_email(body.customer.email) if body.customer and body.customer.email
            else (body.customer.company_name.strip().lower() if body.customer else "new-customer")
        )
        project_key = body.project_id or body.project_name.strip().lower()
        # Serialize identical draft creation attempts. This protects against rapid
        # double clicks and repeated browser requests, not just this frontend button.
        lock_key = f"inquiry-draft:{user.id}:{workspace}:{customer_key}:{project_key}"
        if db.get_bind().dialect.name == "postgresql":
            db.execute(select(func.pg_advisory_xact_lock(func.hashtext(lock_key))))
        recent_cutoff = datetime.now(timezone.utc) - timedelta(seconds=30)
        recent_stmt = select(m.Inquiry).join(
            m.Project, m.Inquiry.project_id == m.Project.id
        ).join(
            m.Customer, m.Project.customer_id == m.Customer.id
        ).where(
            m.Inquiry.workspace == workspace,
            m.Inquiry.owner_id == user.id,
            m.Inquiry.status == "DRAFT",
            m.Inquiry.created_at >= recent_cutoff,
        )
        if body.project_id:
            recent_stmt = recent_stmt.where(m.Project.id == body.project_id)
        else:
            recent_stmt = recent_stmt.where(
                func.lower(m.Project.name) == body.project_name.strip().lower()
            )
            if body.customer_id:
                recent_stmt = recent_stmt.where(m.Customer.id == body.customer_id)
            elif body.customer and body.customer.email:
                recent_stmt = recent_stmt.where(
                    func.lower(m.Customer.email) == normalize_email(body.customer.email)
                )
            elif body.customer:
                recent_stmt = recent_stmt.where(
                    func.lower(m.Customer.company_name) == body.customer.company_name.strip().lower()
                )
                if body.customer.contact_person:
                    recent_stmt = recent_stmt.where(
                        func.lower(m.Customer.contact_person) == body.customer.contact_person.strip().lower()
                    )
        recent_request = db.scalar(recent_stmt.order_by(desc(m.Inquiry.created_at)).limit(1))
        if recent_request:
            return inquiry_out(recent_request)
        customer = resolve_customer(db, user, body.customer_id, body.customer)
        if body.project_id:
            project = db.get(m.Project, body.project_id)
            if not project: raise HTTPException(404, "Project not found")
            ensure_project_application(db, user, project.id, workspace)
            if project.customer_id != customer.id: raise HTTPException(409, "Project does not belong to selected customer")
            recent_draft = db.scalar(select(m.Inquiry).where(
                m.Inquiry.project_id == project.id,
                m.Inquiry.workspace == workspace,
                m.Inquiry.owner_id == user.id,
                m.Inquiry.status == "DRAFT",
                m.Inquiry.created_at >= recent_cutoff,
            ).order_by(desc(m.Inquiry.created_at)).limit(1))
            if recent_draft:
                return inquiry_out(recent_draft)
        else:
            duplicate = db.scalar(select(m.Project).where(
                m.Project.customer_id == customer.id,
                func.lower(m.Project.name) == body.project_name.strip().lower(),
                m.Project.status == "ACTIVE",
            ))
            if duplicate:
                recent_draft = db.scalar(select(m.Inquiry).where(
                    m.Inquiry.project_id == duplicate.id,
                    m.Inquiry.workspace == workspace,
                    m.Inquiry.owner_id == user.id,
                    m.Inquiry.status == "DRAFT",
                    m.Inquiry.created_at >= recent_cutoff,
                ).order_by(desc(m.Inquiry.created_at)).limit(1))
                if recent_draft:
                    return inquiry_out(recent_draft)
                raise HTTPException(409, "A project with this name already exists; select the existing project")
            project = m.Project(customer_id=customer.id, name=body.project_name.strip(), address=body.address,
                                city=body.city, state=body.state, workspace_scope=[workspace], owner_id=user.id)
            db.add(project); db.flush(); audit(db, user.id, "project.created", "project", project.id)
        if body.partner:
            partner = m.Partner(**body.partner.model_dump()); db.add(partner); db.flush(); project.partner_id = partner.id
        inquiry_number = (body.number or next_number(db, "inquiry", "ANIPL")).strip().upper()
        if db.scalar(select(m.Inquiry.id).where(func.lower(m.Inquiry.number) == inquiry_number.lower())):
            raise HTTPException(409, "Inquiry number already exists")
        inquiry = m.Inquiry(number=inquiry_number, customer_id=customer.id,
                            project_id=project.id, workspace=workspace, workspace_scope=[workspace], owner_id=user.id,
                            status="DRAFT", wizard_step=body.wizard_step, notes=body.notes, source="ADMIN")
        db.add(inquiry); db.flush()
        floors_data = normalize_floors(body)
        building = update_project_structure(db, project, inquiry, body.building_id, body.building_name, floors_data, user.id)
        inquiry.building_id = building.id
        inquiry.is_project_wide = False
        estimate_inquiry(db, inquiry)
        audit(db, user.id, "inquiry.drafted", "inquiry", inquiry.id, {"number": inquiry.number})
        db.commit(); db.refresh(inquiry)
        return inquiry_out(inquiry)
    except HTTPException:
        db.rollback(); raise
    except Exception:
        db.rollback(); raise


@router.patch("/inquiries/{iid}", dependencies=[Depends(require_csrf)])
def update_inquiry(iid: str, body: InquiryUpdate, db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    admin_required(user)
    i = db.get(m.Inquiry, iid)
    if not i: raise HTTPException(404, "Inquiry not found")
    ensure_record_access(db, user, i)
    project = i.project
    if body.number is not None:
        inquiry_number = body.number.strip().upper()
        duplicate_number = db.scalar(select(m.Inquiry.id).where(
            func.lower(m.Inquiry.number) == inquiry_number.lower(), m.Inquiry.id != i.id,
        ))
        if duplicate_number:
            raise HTTPException(409, "Inquiry number already exists")
        i.number = inquiry_number
    if body.customer_id or body.customer:
        previous_customer = project.customer
        customer = resolve_customer(db, user, body.customer_id, body.customer)
        i.customer_id = customer.id; project.customer_id = customer.id
        if previous_customer and previous_customer.id != customer.id:
            db.flush()
            remaining_projects = db.scalar(select(func.count(m.Project.id)).where(
                m.Project.customer_id == previous_customer.id,
                m.Project.status != "ARCHIVED",
            )) or 0
            remaining_inquiries = db.scalar(select(func.count(m.Inquiry.id)).where(
                m.Inquiry.customer_id == previous_customer.id,
            )) or 0
            if not remaining_projects and not remaining_inquiries:
                previous_customer.status = "ARCHIVED"
    if body.project_name is not None: project.name = body.project_name.strip()
    if body.address is not None: project.address = body.address
    if body.city is not None: project.city = body.city
    if body.state is not None: project.state = body.state
    if body.remove_partner:
        project.partner_id = None
    elif body.partner:
        if project.partner:
            for key, val in body.partner.model_dump().items(): setattr(project.partner, key, val)
        else:
            partner = m.Partner(**body.partner.model_dump()); db.add(partner); db.flush(); project.partner_id = partner.id
    if body.notes is not None: i.notes = body.notes
    if body.wizard_step is not None: i.wizard_step = body.wizard_step
    if body.building_id is not None and body.floors_data is None:
        building = db.get(m.Building, body.building_id)
        if not building or building.project_id != project.id:
            raise HTTPException(422, "Selected building does not belong to this project")
        i.building_id = building.id
    if body.floors_data is not None:
        current_building = db.get(m.Building, body.building_id or i.building_id) if (body.building_id or i.building_id) else None
        target_building = update_project_structure(
            db, project, i, body.building_id or i.building_id,
            body.building_name or (current_building.name if current_building else "Tower A"),
            body.floors_data, user.id,
        )
        i.building_id = target_building.id
        i.is_project_wide = False
    if body.workspace is not None:
        target_workspace = body.workspace.upper()
        ensure_workspace(user, target_workspace)
        if target_workspace not in {"LIGHTING", "AUTOMATION"}:
            raise HTTPException(422, "Application must be LIGHTING or AUTOMATION")
        if target_workspace != i.workspace and i.status != "DRAFT":
            raise HTTPException(409, "Application can only be changed while the inquiry is a draft")
        incompatible_requirement = db.scalar(
            select(m.RoomRequirement.id)
            .join(m.Product, m.Product.id == m.RoomRequirement.product_id)
            .where(m.RoomRequirement.inquiry_id == i.id, m.Product.workspace != target_workspace)
            .limit(1)
        )
        if incompatible_requirement:
            raise HTTPException(422, "Remove products from the current application before changing it")
        i.workspace = target_workspace
        i.workspace_scope = [target_workspace]
        project.workspace_scope = sorted(set(project.workspace_scope or []) | {target_workspace})
    estimate_inquiry(db, i)
    audit(db, user.id, "inquiry.modified", "inquiry", i.id)
    db.commit(); return inquiry_detail(iid, db, user)


@router.post("/inquiries/{iid}/submit", dependencies=[Depends(require_csrf)])
def submit_inquiry(iid: str, db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    admin_required(user)
    i = db.get(m.Inquiry, iid)
    if not i: raise HTTPException(404, "Inquiry not found")
    ensure_record_access(db, user, i)
    if i.status != "DRAFT": raise HTTPException(409, "Only a DRAFT inquiry can be submitted")
    if not boq_rows(db, i.id): raise HTTPException(422, "Add at least one room product before submission")
    i.status = "IN_PROCESS"; i.wizard_step = 5; i.submitted_at = datetime.now(timezone.utc)
    estimate_inquiry(db, i)
    try:
        quotation = create_quotation_from_inquiry(db, i, user.id)
    except ValueError as exc:
        db.rollback()
        raise HTTPException(422, str(exc))
    audit(db, user.id, "inquiry.submitted", "inquiry", i.id, {"quotation_id": quotation.id})
    db.commit(); db.refresh(i)
    result = inquiry_out(i)
    result["quotation"] = quote_out(quotation, db, False, True)
    result["boq"] = [{**row, "quantity": f(row["quantity"]), "rate": f(row["rate"]),
                       "tax_rate": f(row["tax_rate"]), "line_subtotal": f(row["line_subtotal"]),
                       "tax_amount": f(row["tax_amount"]), "line_total": f(row["line_total"])}
                      for row in boq_rows(db, i.id)]
    return result


@router.get("/inquiries/{iid}/boq")
def inquiry_boq(iid: str, db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    i = db.get(m.Inquiry, iid)
    if not i: raise HTTPException(404, "Inquiry not found")
    ensure_workspace(user, i.workspace)
    ensure_record_access(db, user, i)
    ensure_project_access(db, user, i.project_id)
    result = []
    for row in boq_rows(db, iid):
        value = {**row, "quantity": f(row["quantity"])}
        if can_view_prices(db, user, i.project_id):
            value.update({"rate": f(row["rate"]), "tax_rate": f(row["tax_rate"])})
        else:
            for key in ("rate", "tax_rate", "line_subtotal", "tax_amount", "line_total"): value.pop(key, None)
        if user.role not in ADMIN_ROLES: value.pop("pricing_explanation", None)
        result.append(value)
    return result


@router.get("/inquiries/{iid}/boq.xlsx")
def inquiry_boq_excel(iid: str, db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    i = db.get(m.Inquiry, iid)
    if not i: raise HTTPException(404, "Inquiry not found")
    ensure_workspace(user, i.workspace)
    ensure_record_access(db, user, i)
    ensure_project_access(db, user, i.project_id)
    wb = Workbook(); ws = wb.active; ws.title = "BOQ"
    headers = ["Product ID", "Product", "System", "Category", "Unit", "Quantity"]
    if user.role in ADMIN_ROLES: headers += ["Rate", "Tax %"]
    ws.append(headers)
    for r in boq_rows(db, iid):
        values = [r["sku"], r["name"], r["workspace"], r["category"], r["unit"], float(r["quantity"])]
        if user.role in ADMIN_ROLES: values += [float(r["rate"]), float(r["tax_rate"])]
        ws.append(values)
    bio = BytesIO(); wb.save(bio); bio.seek(0)
    audit(db, user.id, "inquiry.boq_exported", "inquiry", i.id); db.commit()
    return StreamingResponse(bio, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                             headers={"Content-Disposition": f'attachment; filename="{i.number}-BOQ.xlsx"'})


@router.get("/inquiries/{iid}/quotation")
def inquiry_quotation(iid: str, db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    i = db.get(m.Inquiry, iid)
    if not i: raise HTTPException(404, "Inquiry not found")
    ensure_workspace(user, i.workspace)
    ensure_record_access(db, user, i)
    ensure_project_access(db, user, i.project_id)
    q = db.scalar(select(m.Quotation).where(m.Quotation.inquiry_id == iid).order_by(desc(m.Quotation.quotation_date)).limit(1))
    require_project_permission(db, user, i.project_id, "commercial.documents.view")
    return quote_out(q, db, include_price=can_view_prices(db, user, i.project_id)) if q else None


@router.post("/inquiries/{iid}/quotation", dependencies=[Depends(require_csrf)])
def make_quotation(iid: str, db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    admin_required(user)
    i = db.get(m.Inquiry, iid)
    if not i: raise HTTPException(404, "Inquiry not found")
    ensure_record_access(db, user, i)
    try:
        q = create_quotation_from_inquiry(db, i, user.id)
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    db.commit(); return quote_out(q, db)


@router.post("/inquiries/{iid}/quotation/refresh", dependencies=[Depends(require_csrf)])
def refresh_quotation(iid: str, db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    admin_required(user)
    i = db.get(m.Inquiry, iid)
    if not i: raise HTTPException(404, "Inquiry not found")
    ensure_record_access(db, user, i)
    q = db.scalar(select(m.Quotation).where(m.Quotation.inquiry_id == iid).order_by(desc(m.Quotation.quotation_date)).limit(1))
    if not q: raise HTTPException(404, "Quotation not found")
    try: replace_draft_quotation_items(db, q, i, user.id)
    except ValueError as exc: raise HTTPException(409, str(exc))
    db.commit(); return quote_out(q, db)


@router.post("/inquiries/{iid}/quotation/revision", dependencies=[Depends(require_csrf)])
def new_quotation_revision(iid: str, db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    admin_required(user)
    i = db.get(m.Inquiry, iid)
    if not i: raise HTTPException(404, "Inquiry not found")
    ensure_record_access(db, user, i)
    try:
        q = create_quotation_revision(db, i, user.id)
    except ValueError as exc:
        raise HTTPException(409, str(exc))
    db.commit()
    return quote_out(q, db)


@router.post("/product-requests", dependencies=[Depends(require_csrf)])
def product_request(body: ProductRequestIn, db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    raise HTTPException(403, "Customer product requests are disabled; contact the project team")
    if user.role in ADMIN_ROLES: raise HTTPException(422, "Use the inquiry workflow for admin-created requests")
    require_project_permission(db, user, body.project_id, "requests.create")
    project = db.get(m.Project, body.project_id)
    requested_rooms = [db.get(m.Room, item.room_id) for item in body.items]
    if any(room is None for room in requested_rooms):
        raise HTTPException(422, "Every request item must reference an existing room")
    building_ids = {room.floor.building_id for room in requested_rooms if room}
    if len(building_ids) != 1:
        raise HTTPException(422, "Submit separate product requests for different buildings")
    building = db.get(m.Building, next(iter(building_ids)))
    if not building or building.project_id != project.id:
        raise HTTPException(403, "Selected room does not belong to your assigned project")
    workspace = body.workspace.upper(); ensure_workspace(user, workspace)
    if workspace not in {"LIGHTING", "AUTOMATION"}: raise HTTPException(422, "Application must be LIGHTING or AUTOMATION")
    inquiry = m.Inquiry(number=next_number(db, "inquiry", "ANIPL"), customer_id=project.customer_id,
                        project_id=project.id, building_id=building.id, is_project_wide=False,
                        workspace=workspace, workspace_scope=[workspace], owner_id=user.id, status="IN_PROCESS", wizard_step=5,
                        source="USER_REQUEST", notes=body.notes, submitted_at=datetime.now(timezone.utc))
    db.add(inquiry); db.flush(); workspaces = set()
    for item in body.items:
        p = db.get(m.Product, item.product_id)
        if not p or p.status != "ACTIVE": raise HTTPException(422, f"Invalid product {item.product_id}")
        if p.workspace != workspace: raise HTTPException(422, "Cross-application product selection is not allowed")
        room = db.get(m.Room, item.room_id)
        room_project = room.floor.building.project_id
        if room_project != project.id: raise HTTPException(403, "Room does not belong to your assigned project")
        existing = db.scalar(select(m.RoomRequirement).where(m.RoomRequirement.inquiry_id == inquiry.id,
                                                              m.RoomRequirement.room_id == room.id,
                                                              m.RoomRequirement.product_id == p.id))
        if existing: existing.quantity += item.quantity
        else: db.add(m.RoomRequirement(inquiry_id=inquiry.id, room_id=room.id, product_id=p.id,
                                       quantity=item.quantity, unit=p.unit, notes=item.notes))
        workspaces.add(p.workspace)
    inquiry.workspace_scope = [workspace]; estimate_inquiry(db, inquiry)
    audit(db, user.id, "product_request.submitted", "inquiry", inquiry.id, {"project_id": project.id})
    db.commit(); return inquiry_out(inquiry)


# ---------- quotations / orders / invoices ----------
@router.get("/quotations")
def quotations(workspace: str | None = None, db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    stmt = select(m.Quotation)
    workspace = workspace or getattr(user, "_active_workspace", None)
    if workspace:
        w = workspace.upper(); ensure_workspace(user, w); stmt = stmt.where(m.Quotation.workspace == w)
    if user.role not in ADMIN_ROLES: stmt = stmt.where(m.Quotation.project_id.in_(accessible_project_ids(db, user)))
    rows = filter_records(db, user, db.scalars(stmt.order_by(desc(m.Quotation.quotation_date))).all())
    return [quote_out(q, db, False, can_view_prices(db, user, q.project_id)) for q in rows
            if can_view_commercial(db, user, q.project_id)]


@router.get("/quotations/{qid}")
def quotation_detail(qid: str, db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    q = db.get(m.Quotation, qid)
    if not q: raise HTTPException(404, "Quotation not found")
    ensure_record_access(db, user, q)
    ensure_workspace(user, q.workspace)
    ensure_record_access(db, user, q)
    require_project_permission(db, user, q.project_id, "commercial.documents.view")
    return quote_out(q, db, True, can_view_prices(db, user, q.project_id))


@router.patch("/quotations/{qid}/discount", dependencies=[Depends(require_csrf)])
def quotation_discount(qid: str, body: DiscountIn, db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    admin_required(user)
    q = db.get(m.Quotation, qid)
    if not q: raise HTTPException(404, "Quotation not found")
    ensure_record_access(db, user, q)
    ensure_workspace(user, q.workspace)
    if q.status != "DRAFT": raise HTTPException(409, "Discount can only be changed while quotation is DRAFT")
    q.discount_percent = max(Decimal("0"), min(Decimal("100"), body.discount_percent)); recalc_quotation(db, q)
    audit(db, user.id, "quotation.discount_changed", "quotation", q.id, {"discount_percent": float(q.discount_percent)})
    db.commit(); return quote_out(q, db)


@router.post("/quotations/{qid}/status", dependencies=[Depends(require_csrf)])
def quotation_status(qid: str, body: StatusIn, db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    admin_required(user)
    q = db.get(m.Quotation, qid)
    if not q: raise HTTPException(404, "Quotation not found")
    ensure_record_access(db, user, q)
    new = body.status.upper(); allowed = {
        "DRAFT": {"SENT", "REJECTED"},
        "SENT": {"ACCEPTED", "REJECTED", "EXPIRED", "SUPERSEDED"},
        "ACCEPTED": set(), "REJECTED": set(), "EXPIRED": set(), "SUPERSEDED": set(),
    }
    if new not in allowed.get(q.status, set()): raise HTTPException(400, f"Invalid transition {q.status} -> {new}")
    if new == "SENT":
        thresholds = [Decimal(x) for x in db.scalars(select(m.PricingRule.approval_threshold_percent).where(
            m.PricingRule.status == "ACTIVE", m.PricingRule.approval_threshold_percent.is_not(None))).all()]
        if thresholds and Decimal(q.discount_percent or 0) > min(thresholds):
            approval = db.scalar(select(m.ApprovalRequest).where(
                m.ApprovalRequest.entity_type == "QUOTATION", m.ApprovalRequest.entity_id == q.id,
                m.ApprovalRequest.rule_code == "PRICING_DISCOUNT", m.ApprovalRequest.status == "APPROVED"))
            if not approval:
                pending = db.scalar(select(m.ApprovalRequest).where(
                    m.ApprovalRequest.entity_type == "QUOTATION", m.ApprovalRequest.entity_id == q.id,
                    m.ApprovalRequest.rule_code == "PRICING_DISCOUNT", m.ApprovalRequest.status == "PENDING"))
                if not pending:
                    db.add(m.ApprovalRequest(entity_type="QUOTATION", entity_id=q.id, project_id=q.project_id,
                        rule_code="PRICING_DISCOUNT", status="PENDING", requested_by=user.id,
                        comments=f"Discount {q.discount_percent}% exceeds approval threshold {min(thresholds)}%"))
                    db.commit()
                raise HTTPException(409, "Discount approval is required before sending this quotation")
    old = q.status; q.status = new
    if new == "SENT":
        q.sent_at = datetime.now(timezone.utc)
        inquiry = db.get(m.Inquiry, q.inquiry_id) if q.inquiry_id else None
        if inquiry and inquiry.status == "IN_PROCESS":
            inquiry.status = "QUOTED"
    if new == "ACCEPTED": q.accepted_at = datetime.now(timezone.utc)
    audit(db, user.id, "quotation.status_changed", "quotation", q.id, {"from": old, "to": new}); db.commit()
    return quote_out(q, db)


@router.post("/quotations/{qid}/order", dependencies=[Depends(require_csrf)])
def quotation_to_order(qid: str, db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    admin_required(user)
    q = db.get(m.Quotation, qid)
    if not q: raise HTTPException(404, "Quotation not found")
    ensure_record_access(db, user, q)
    try: o = convert_quotation_to_order(db, q, user.id)
    except ValueError as e: raise HTTPException(400, str(e))
    db.commit(); return order_out(o, db)


@router.get("/quotations/{qid}/pdf")
def quote_pdf(qid: str, download: bool = Query(False), db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    q = db.get(m.Quotation, qid)
    if not q: raise HTTPException(404, "Quotation not found")
    ensure_workspace(user, q.workspace)
    ensure_record_access(db, user, q)
    require_project_permission(db, user, q.project_id, "commercial.documents.view")
    if not can_view_prices(db, user, q.project_id):
        raise HTTPException(403, "Price permission is required for this quotation document")
    filename = document_filename("Quotation", q.number, q.project.name or q.customer.company_name)
    return Response(quotation_pdf(db, q), media_type="application/pdf",
                    headers={"Content-Disposition": pdf_disposition(filename, download),
                             "X-Content-Type-Options": "nosniff"})


@router.get("/orders")
def orders(workspace: str | None = None, db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    stmt = select(m.Order)
    workspace = workspace or getattr(user, "_active_workspace", None)
    if workspace:
        w = workspace.upper(); ensure_workspace(user, w); stmt = stmt.where(m.Order.workspace == w)
    if user.role not in ADMIN_ROLES: stmt = stmt.where(m.Order.project_id.in_(accessible_project_ids(db, user)))
    rows = filter_records(db, user, db.scalars(stmt.order_by(desc(m.Order.order_date))).all())
    return [order_out(o, db, False, can_view_prices(db, user, o.project_id)) for o in rows
            if can_view_commercial(db, user, o.project_id)]


@router.get("/orders/{oid}")
def order_detail(oid: str, db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    o = db.get(m.Order, oid)
    if not o: raise HTTPException(404, "Order not found")
    ensure_workspace(user, o.workspace)
    ensure_record_access(db, user, o)
    require_project_permission(db, user, o.project_id, "commercial.documents.view")
    return order_out(o, db, True, can_view_prices(db, user, o.project_id))


@router.post("/orders/{oid}/status", dependencies=[Depends(require_csrf)])
def order_status(oid: str, body: StatusIn, db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    admin_required(user)
    o = db.get(m.Order, oid)
    if not o: raise HTTPException(404, "Order not found")
    ensure_record_access(db, user, o)
    try: update_order_status(db, o, body.status.upper(), user.id)
    except ValueError as e: raise HTTPException(400, str(e))
    db.commit(); return order_out(o, db)


@router.post("/orders/{oid}/invoice", dependencies=[Depends(require_csrf)])
def order_invoice(oid: str, db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    admin_required(user)
    o = db.get(m.Order, oid)
    if not o: raise HTTPException(404, "Order not found")
    ensure_record_access(db, user, o)
    try:
        inv = create_invoice_from_order(db, o, user.id)
    except ValueError as exc:
        raise HTTPException(409, str(exc))
    db.commit(); return invoice_out(inv, db)


@router.get("/invoices")
def invoices(workspace: str | None = None, db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    stmt = select(m.Invoice)
    workspace = workspace or getattr(user, "_active_workspace", None)
    if workspace:
        w = workspace.upper(); ensure_workspace(user, w); stmt = stmt.where(m.Invoice.workspace == w)
    if user.role not in ADMIN_ROLES: stmt = stmt.where(m.Invoice.project_id.in_(accessible_project_ids(db, user)))
    rows = filter_records(db, user, db.scalars(stmt.order_by(desc(m.Invoice.invoice_date))).all())
    return [invoice_out(i, db, can_view_prices(db, user, i.project_id or i.order.project_id)) for i in rows
            if can_view_commercial(db, user, i.project_id or i.order.project_id)]


@router.get("/invoices/{iid}")
def invoice_detail(iid: str, db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    inv = db.get(m.Invoice, iid)
    if not inv: raise HTTPException(404, "Invoice not found")
    ensure_workspace(user, inv.workspace)
    ensure_record_access(db, user, inv)
    pid = inv.project_id or inv.order.project_id
    require_project_permission(db, user, pid, "commercial.documents.view")
    return invoice_out(inv, db, can_view_prices(db, user, pid))


@router.get("/invoices/{iid}/pdf")
def invoice_pdf_ep(iid: str, download: bool = Query(False), db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    inv = db.get(m.Invoice, iid)
    if not inv: raise HTTPException(404, "Invoice not found")
    ensure_workspace(user, inv.workspace)
    ensure_record_access(db, user, inv)
    pid = inv.project_id or inv.order.project_id
    require_project_permission(db, user, pid, "commercial.documents.view")
    if not can_view_prices(db, user, pid):
        raise HTTPException(403, "Price permission is required for this invoice document")
    subject = inv.project.name if inv.project else inv.customer.company_name
    filename = document_filename("Invoice", inv.number, subject)
    return Response(invoice_pdf(db, inv), media_type="application/pdf",
                    headers={"Content-Disposition": pdf_disposition(filename, download),
                             "X-Content-Type-Options": "nosniff"})


# ---------- admin users/settings/audit ----------
@router.get("/users/lookup")
def lookup_user(email: str, db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    admin_required(user)
    target = db.scalar(select(m.User).where(func.lower(func.trim(m.User.email)) == normalize_email(email)))
    if target and user.role == "ADMIN" and not (target.role == "USER" and target.created_by_id == user.id):
        target = None
    return {"user": user_out(target) if target else None}


@router.post("/projects/{pid}/users/{uid}/resend", dependencies=[Depends(require_csrf)])
def resend_project_access(pid: str, uid: str, db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    from .onboarding import dispatch
    admin_required(user)
    ensure_project_access(db, user, pid)
    membership = db.scalar(select(m.ProjectUser).where(m.ProjectUser.project_id == pid, m.ProjectUser.user_id == uid))
    if not membership or membership.status != "ACTIVE": raise HTTPException(409, "Restore project access before resending")
    if membership.user.status == "DISABLED": raise HTTPException(409, "Re-enable the account explicitly before resending")
    applications = sorted(set(membership.workspace_scope if membership.workspace_scope is not None else membership.user.workspaces).intersection(membership.project.workspace_scope or []))
    for application in applications: ensure_workspace(user, application)
    return dispatch(db, user, membership.user, membership.project, applications,
                    building_id=membership.building_id, role=membership.role)


@router.post("/projects/{pid}/users/{uid}/reissue-temporary", dependencies=[Depends(require_csrf)])
def reissue_temporary(pid: str, uid: str, db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    from .onboarding import dispatch
    admin_required(user)
    ensure_project_access(db, user, pid)
    membership = db.scalar(select(m.ProjectUser).where(m.ProjectUser.project_id == pid, m.ProjectUser.user_id == uid))
    if not membership or membership.status != "ACTIVE" or membership.user.status == "DISABLED": raise HTTPException(409, "Restore account/project access first")
    if not membership.user.must_change_password and membership.user.status != "PENDING": raise HTTPException(409, "An established password cannot be reissued")
    applications = sorted(set(membership.workspace_scope if membership.workspace_scope is not None else membership.user.workspaces).intersection(membership.project.workspace_scope or []))
    for application in applications: ensure_workspace(user, application)
    return dispatch(db, user, membership.user, membership.project, applications, building_id=membership.building_id,
                    role=membership.role, method="TEMPORARY_PASSWORD", new_account=True)


@router.get("/users")
def users(db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    admin_required(user)
    stmt = select(m.User).order_by(m.User.name)
    if user.role == "ADMIN": stmt = stmt.where(m.User.created_by_id == user.id, m.User.role == "USER")
    output = []
    for account in db.scalars(stmt).all():
        row = user_out(account)
        if account.role == "ADMIN":
            row["project_ids"] = list(db.scalars(select(m.Project.id).where(m.Project.owner_id == account.id)).all())
        else:
            memberships = db.scalars(select(m.ProjectUser).where(
                m.ProjectUser.user_id == account.id, m.ProjectUser.status == "ACTIVE"
            )).all()
            row["project_ids"] = [membership.project_id for membership in memberships]
            row["permissions"] = sorted({permission for membership in memberships for permission in (membership.permissions or [])})
        output.append(row)
    return output


def _send_account_invitation_email(account: m.User, link: str) -> bool:
    import smtplib
    from email.message import EmailMessage
    if not settings.smtp_host: return False
    mail = EmailMessage(); mail["Subject"] = f"Complete your AlphaNumeric {account.role.replace('_',' ').title()} registration"
    mail["From"] = settings.smtp_from; mail["To"] = account.email
    mail.set_content(f"Hello {account.name},\n\nYour AlphaNumeric account has been created.\n\nEmail: {account.email}\nRole: {account.role}\n\nComplete registration and choose your password: {link}\n\nThis link expires in {settings.invitation_expiry_hours} hours. Your login email cannot be changed during registration.")
    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as smtp:
        if settings.smtp_use_tls: smtp.starttls()
        if settings.smtp_username: smtp.login(settings.smtp_username, settings.smtp_password or "")
        smtp.send_message(mail)
    return True


@router.post("/users/invite", dependencies=[Depends(require_csrf)])
def invite_user(body: AccountInviteIn, db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    from .onboarding import public_url
    base = public_url()
    admin_required(user); role = body.role.upper().strip()
    if role not in {"ADMIN", "USER"}: raise HTTPException(422, "Role must be ADMIN or USER")
    if role == "ADMIN" and user.role != "SUPER_ADMIN": raise HTTPException(403, "Only the super admin can create administrators")
    email = normalize_email(body.email)
    if db.scalar(select(m.User.id).where(func.lower(func.trim(m.User.email)) == email)): raise HTTPException(409, "Email already exists")
    if any(x.upper() not in {"LIGHTING", "AUTOMATION"} for x in body.workspaces): raise HTTPException(422, "Invalid application")
    workspaces = sorted({x.upper() for x in body.workspaces})
    if not workspaces: raise HTTPException(422, "Select at least one application")
    for application in workspaces: ensure_workspace(user, application)
    account = m.User(name=body.name.strip(), email=email, phone=body.phone, password_hash=hash_password(secrets.token_urlsafe(48)), role=role, status="PENDING", workspaces=workspaces, permissions=[], created_by_id=user.id)
    db.add(account); db.flush(); raw = secrets.token_urlsafe(48); now = datetime.now(timezone.utc)
    invite = m.AccountInvitation(user_id=account.id, normalized_email=email, token_hash=token_hash(raw), role=role, status="PENDING", expires_at=now + timedelta(hours=settings.invitation_expiry_hours), created_by=user.id, email_dispatch_state="NOT_SENT", created_at=now)
    db.add(invite); db.flush(); link = f"{base}/activate?token={raw}"; accepted = False; warning = None
    try: accepted = _send_account_invitation_email(account, link); invite.email_dispatch_state = "SMTP_ACCEPTED" if accepted else "NOT_CONFIGURED"
    except Exception: invite.email_dispatch_state = "FAILED"; warning = "Account created, but the registration email failed. Configure SMTP and resend the invitation."
    invite.last_sent_at = now; audit(db, user.id, "account.invited", "user", account.id, {"role": role}); db.commit()
    return {"user": user_out(account), "invitation_id": invite.id, "email_dispatch_state": invite.email_dispatch_state, "smtp_accepted": accepted, "activation_link": link if not accepted and settings.environment != "production" else None, "warning": warning or (None if accepted else "Account created. Configure SMTP and resend the invitation.")}


@router.post("/users/{uid}/invite/resend", dependencies=[Depends(require_csrf)])
def resend_account_invite(uid: str, db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    from .onboarding import public_url, invalidate_pending
    base = public_url()
    admin_required(user); account = db.scalar(select(m.User).where(m.User.id == uid).with_for_update().execution_options(populate_existing=True))
    if not account: raise HTTPException(404, "User not found")
    if user.role == "ADMIN" and account.created_by_id != user.id: raise HTTPException(403, "User belongs to another administrator")
    if account.role == "ADMIN" and user.role != "SUPER_ADMIN": raise HTTPException(403, "Only super admin can manage administrators")
    if account.status == "ACTIVE": raise HTTPException(409, "Account is already active")
    if account.status == "DISABLED": raise HTTPException(409, "Re-enable the account before resending")
    now = datetime.now(timezone.utc)
    invalidate_pending(db, account)
    raw = secrets.token_urlsafe(48); row=m.AccountInvitation(user_id=uid, normalized_email=normalize_email(account.email), token_hash=token_hash(raw), role=account.role, status="PENDING", expires_at=now+timedelta(hours=settings.invitation_expiry_hours), created_by=user.id, created_at=now)
    db.add(row); db.flush(); link=f"{base}/activate?token={raw}"; accepted=False
    try: accepted=_send_account_invitation_email(account,link); row.email_dispatch_state="SMTP_ACCEPTED" if accepted else "NOT_CONFIGURED"
    except Exception: row.email_dispatch_state="FAILED"
    row.last_sent_at=now; audit(db, user.id, "account.invitation_resent", "user", uid); db.commit(); return {"invitation_id":row.id,"smtp_accepted":accepted,"activation_link":link if not accepted and settings.environment != "production" else None,"email_dispatch_state":row.email_dispatch_state}


@router.post("/users", dependencies=[Depends(require_csrf)])
def create_user(body: ManagedAccountIn, db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    from .clerk_auth import create_clerk_user
    from .onboarding import READ_ONLY_PERMISSIONS
    admin_required(user); role=body.role.upper()
    if role == "ADMIN" and user.role != "SUPER_ADMIN": raise HTTPException(403, "Only super admin can create administrators")
    if role not in {"ADMIN","USER"}: raise HTTPException(422,"Use ADMIN or USER for managed accounts")
    if db.scalar(select(m.User).where(func.lower(func.trim(m.User.email)) == normalize_email(body.email))): raise HTTPException(409, "Email already exists")
    projects = []
    for project_id in dict.fromkeys(body.project_ids):
        project = db.get(m.Project, project_id)
        if not project or project.status == "ARCHIVED":
            raise HTTPException(422, "One or more selected projects no longer exist")
        # Super Admin access management is intentionally cross-application.
        # Do not let the page's active Lighting/Automation header reject a
        # project from the other application.
        if user.role != "SUPER_ADMIN":
            ensure_project_access(db, user, project_id)
        projects.append(project)
    if role == "USER" and not projects: raise HTTPException(422, "Assign at least one project to a user")
    workspaces = sorted({workspace for project in projects for workspace in (project.workspace_scope or [])})
    u = m.User(name=body.name.strip(), email=normalize_email(body.email), phone=body.phone,
        password_hash=hash_password(body.temporary_password), role=role, status="ACTIVE",
        workspaces=workspaces, permissions=[], must_change_password=True,
        temporary_password_expires_at=datetime.now(timezone.utc) + timedelta(hours=settings.temporary_password_expiry_hours),
        created_by_id=user.id)
    db.add(u); db.flush()
    if role == "ADMIN":
        for project in projects: project.owner_id = u.id
    else:
        for project in projects:
            db.add(m.ProjectUser(project_id=project.id, user_id=u.id, role="PROJECT_USER",
                workspace_scope=project.workspace_scope or [], permissions=READ_ONLY_PERMISSIONS,
                status="ACTIVE", created_by=user.id))
    try:
        u.clerk_user_id = create_clerk_user(u, body.temporary_password)
    except Exception as exc:
        db.rollback()
        raise HTTPException(502, "Clerk could not create the account. Check Clerk configuration and password policy.") from exc
    audit(db, user.id, "user.created", "user", u.id, {"role": role, "project_ids": body.project_ids})
    db.commit()
    row = user_out(u); row["project_ids"] = body.project_ids
    return row


@router.post("/auth/clerk-password-confirmed", dependencies=[Depends(require_csrf)])
def clerk_password_confirmed(db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    if not settings.clerk_auth_enabled: raise HTTPException(409, "Clerk authentication is not enabled")
    user.must_change_password = False
    user.temporary_password_expires_at = None
    audit(db, user.id, "user.clerk_password_confirmed", "user", user.id)
    db.commit()
    return {"ok": True}


@router.post("/users/{uid}/status", dependencies=[Depends(require_csrf)])
def user_status(uid: str, body: StatusIn, db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    admin_required(user); u = db.scalar(select(m.User).where(m.User.id == uid).with_for_update())
    if not u: raise HTTPException(404, "User not found")
    if user.role == "ADMIN" and (u.created_by_id != user.id or u.role != "USER"): raise HTTPException(403, "You can only manage users you created")
    if u.role == "ADMIN" and user.role != "SUPER_ADMIN": raise HTTPException(403, "Only super admin can manage administrators")
    if u.id == user.id and body.status.upper() != "ACTIVE": raise HTTPException(400, "Cannot disable current user")
    if body.status.upper() not in {"ACTIVE", "DISABLED"}: raise HTTPException(422, "Account status must be ACTIVE or DISABLED")
    requested_status = body.status.upper()
    if u.status != requested_status: u.auth_version += 1; db.execute(delete(m.AuthSession).where(m.AuthSession.user_id == uid))
    if requested_status == "DISABLED":
        for invitation in db.scalars(select(m.CustomerInvitation).where(m.CustomerInvitation.user_id == uid, m.CustomerInvitation.status == "PENDING")): invitation.status = "REVOKED"; invitation.revoked_at = datetime.now(timezone.utc)
        for invitation in db.scalars(select(m.AccountInvitation).where(m.AccountInvitation.user_id == uid, m.AccountInvitation.status == "PENDING")): invitation.status = "REVOKED"; invitation.revoked_at = datetime.now(timezone.utc)
        if u.status == "PENDING": u.must_change_password = True
        u.temporary_password_expires_at = None
        if u.must_change_password: u.password_hash = hash_password(secrets.token_urlsafe(48))
    # A disabled account that never completed registration must return to
    # PENDING, not ACTIVE, so it cannot log in with a placeholder hash and the
    # creator can safely resend a fresh invitation. Existing activated users
    # return directly to ACTIVE.
    u.status = "PENDING" if requested_status == "ACTIVE" and u.must_change_password else requested_status
    audit(db, user.id, "user.status_changed", "user", u.id, {"status": u.status}); db.commit(); return user_out(u)


@router.delete("/users/{uid}", status_code=204, dependencies=[Depends(require_csrf)])
def delete_user_permanently(uid: str, db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    """Permanently remove a disabled managed account and its login identity.

    Historical business records are preserved. Accounts that still own records
    with required ownership must be reassigned before they can be deleted.
    """
    admin_required(user)
    account = db.scalar(select(m.User).where(m.User.id == uid).with_for_update())
    if not account:
        raise HTTPException(404, "User not found")
    if account.id == user.id:
        raise HTTPException(400, "You cannot permanently delete your own account")
    if user.role == "ADMIN" and (account.created_by_id != user.id or account.role != "USER"):
        raise HTTPException(403, "You can only delete users you created")
    if account.role in {"ADMIN", "SUPER_ADMIN"} and user.role != "SUPER_ADMIN":
        raise HTTPException(403, "Only a super admin can delete administrator accounts")
    if account.status != "DISABLED":
        raise HTTPException(409, "Stop account access before deleting it permanently")
    if account.role == "SUPER_ADMIN":
        remaining = db.scalar(select(func.count()).select_from(m.User).where(
            m.User.role == "SUPER_ADMIN", m.User.id != uid
        )) or 0
        if remaining == 0:
            raise HTTPException(409, "The last super admin account cannot be deleted")

    blockers = []
    owned_projects = db.scalars(select(m.Project).where(m.Project.owner_id == uid)).all()
    owned_inquiries = db.scalars(select(m.Inquiry).where(m.Inquiry.owner_id == uid)).all()
    protected_references = (
        (m.ApprovalRequest, m.ApprovalRequest.requested_by, "approval request"),
        (m.RMARequest, m.RMARequest.requested_by, "RMA request"),
        (m.SupportTicket, m.SupportTicket.created_by, "support ticket"),
    )
    for model, column, label in protected_references:
        count = db.scalar(select(func.count()).select_from(model).where(column == uid)) or 0
        if count:
            blockers.append(f"{count} {label}{'' if count == 1 else 's'}")
    if blockers:
        raise HTTPException(409, "Reassign this account's business records before deletion: " + ", ".join(blockers))

    # Projects and inquiries are operational ownership, not authorship. Preserve
    # them by transferring ownership to the super admin performing the deletion.
    if owned_projects or owned_inquiries:
        if user.role != "SUPER_ADMIN":
            raise HTTPException(409, "A super admin must delete this account because it owns business records")
        for project in owned_projects:
            project.owner_id = user.id
        for inquiry in owned_inquiries:
            inquiry.owner_id = user.id

    if settings.clerk_auth_enabled and account.clerk_user_id:
        try:
            from .clerk_auth import delete_clerk_user
            delete_clerk_user(account.clerk_user_id)
        except Exception as exc:
            raise HTTPException(502, "The external login identity could not be deleted; the local account was kept") from exc

    audit(db, user.id, "user.deleted", "user", account.id, {
        "email": account.email, "name": account.name, "role": account.role,
        "transferred_project_ids": [project.id for project in owned_projects],
        "transferred_inquiry_ids": [inquiry.id for inquiry in owned_inquiries],
    })
    db.flush()

    # Preserve historical rows by clearing optional user references. Delete only
    # dependent access/session rows whose schema explicitly declares CASCADE.
    for table in m.Base.metadata.tables.values():
        for column in table.c:
            user_fks = [fk for fk in column.foreign_keys if fk.column.table.name == "users"]
            if not user_fks:
                continue
            if column.nullable:
                db.execute(table.update().where(column == uid).values({column.name: None}))
            elif any((fk.ondelete or "").upper() == "CASCADE" for fk in user_fks):
                db.execute(table.delete().where(column == uid))

    db.delete(account)
    db.commit()
    return Response(status_code=204)


@router.put("/users/{uid}/projects", dependencies=[Depends(require_csrf)])
def update_user_projects(uid: str, body: ProjectAssignmentsIn, db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    from .onboarding import READ_ONLY_PERMISSIONS
    admin_required(user)
    account = db.get(m.User, uid)
    if not account: raise HTTPException(404, "User not found")
    if account.role != "USER": raise HTTPException(422, "Project memberships can only be edited for user accounts")
    if user.role == "ADMIN" and account.created_by_id != user.id: raise HTTPException(403, "You can only manage users you created")
    selected = set(body.project_ids)
    projects = []
    for project_id in selected:
        project = db.get(m.Project, project_id)
        if not project: raise HTTPException(422, "One or more selected projects no longer exist")
        ensure_project_access(db, user, project_id)
        projects.append(project)
    existing = {row.project_id: row for row in db.scalars(select(m.ProjectUser).where(m.ProjectUser.user_id == uid)).all()}
    for project_id, membership in existing.items():
        if project_id in selected:
            membership.status = "ACTIVE"
        elif user.role == "SUPER_ADMIN" or membership.project.owner_id == user.id:
            membership.status = "SUSPENDED"
    for project in projects:
        if project.id not in existing:
            db.add(m.ProjectUser(project_id=project.id, user_id=uid, role="PROJECT_USER",
                workspace_scope=project.workspace_scope or [], permissions=READ_ONLY_PERMISSIONS,
                status="ACTIVE", created_by=user.id))
    account.workspaces = sorted({workspace for project in projects for workspace in (project.workspace_scope or [])})
    audit(db, user.id, "user.projects_updated", "user", uid, {"project_ids": sorted(selected)})
    db.commit()
    return {"ok": True, "project_ids": sorted(selected)}


@router.put("/users/{uid}/access", dependencies=[Depends(require_csrf)])
def update_managed_access(uid: str, body: ManagedAccessIn, db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    from .onboarding import validate_permissions

    admin_required(user)
    account = db.scalar(select(m.User).where(m.User.id == uid).with_for_update())
    if not account:
        raise HTTPException(404, "User not found")
    if account.role not in {"ADMIN", "USER"}:
        raise HTTPException(422, "Access can only be edited for administrator and user accounts")
    if user.role == "ADMIN" and (account.role != "USER" or account.created_by_id != user.id):
        raise HTTPException(403, "You can only edit users you created")
    if account.role == "ADMIN" and user.role != "SUPER_ADMIN":
        raise HTTPException(403, "Only a super admin can edit administrator access")

    workspaces = sorted({value.upper().strip() for value in body.workspaces})
    if not workspaces or any(value not in {"LIGHTING", "AUTOMATION"} for value in workspaces):
        raise HTTPException(422, "Select Lighting, Automation, or both applications")
    permissions = validate_permissions(body.permissions)
    selected = set(body.project_ids)
    if account.role == "USER" and not selected:
        raise HTTPException(422, "Assign at least one project to a user")

    projects = []
    for project_id in selected:
        project = db.get(m.Project, project_id)
        if not project or project.status == "ARCHIVED":
            raise HTTPException(422, "One or more selected projects no longer exist")
        if user.role != "SUPER_ADMIN":
            ensure_project_access(db, user, project_id)
        allowed = sorted(set(project.workspace_scope or []).intersection(workspaces))
        if not allowed:
            raise HTTPException(422, f"{project.name} does not belong to a selected application")
        projects.append((project, allowed))

    if account.role == "ADMIN":
        owned = db.scalars(select(m.Project).where(m.Project.owner_id == account.id)).all()
        for project in owned:
            if project.id not in selected:
                project.owner_id = user.id
        for project, _ in projects:
            project.owner_id = account.id
        account.permissions = []
    else:
        existing = {row.project_id: row for row in db.scalars(select(m.ProjectUser).where(
            m.ProjectUser.user_id == uid
        )).all()}
        for project_id, membership in existing.items():
            if project_id not in selected and (user.role == "SUPER_ADMIN" or membership.project.owner_id == user.id):
                membership.status = "SUSPENDED"
        for project, allowed in projects:
            membership = existing.get(project.id)
            if membership:
                membership.status = "ACTIVE"
                membership.workspace_scope = allowed
                membership.permissions = permissions
            else:
                db.add(m.ProjectUser(
                    project_id=project.id, user_id=uid, role="PROJECT_USER",
                    workspace_scope=allowed, permissions=permissions,
                    status="ACTIVE", created_by=user.id,
                ))
        account.permissions = []

    account.workspaces = workspaces
    account.auth_version += 1
    db.execute(delete(m.AuthSession).where(m.AuthSession.user_id == uid))
    audit(db, user.id, "user.access_updated", "user", uid, {
        "project_ids": sorted(selected), "workspaces": workspaces,
        "permissions": permissions if account.role == "USER" else [],
    })
    db.commit()
    row = user_out(account)
    row["project_ids"] = sorted(selected)
    row["permissions"] = permissions if account.role == "USER" else []
    return row


@router.get("/settings")
def get_settings_ep(user: m.User = Depends(get_current_user)):
    admin_required(user)
    return {"company_name": settings.company_name, "company_gstin": settings.company_gstin,
            "company_pan": settings.company_pan, "company_address": settings.company_address,
            "company_phone": settings.company_phone, "company_email": settings.company_email,
            "invoice_prefix": "INV", "order_prefix": "ORD", "quotation_prefix": "QT", "inquiry_prefix": "ANIPL"}


@router.get("/audit-logs")
def audit_logs(limit: int = 100, db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    admin_required(user)
    stmt = select(m.AuditLog)
    if user.role == "ADMIN":
        actors = select(m.User.id).where(m.User.created_by_id == user.id, m.User.role == "USER")
        stmt = stmt.where(or_(m.AuditLog.actor_id == user.id, m.AuditLog.actor_id.in_(actors)))
    rows = db.scalars(stmt.order_by(desc(m.AuditLog.created_at)).limit(min(max(limit, 1), 500))).all()
    actor_ids = {r.actor_id for r in rows if r.actor_id}
    actors = {u.id: u.name for u in db.scalars(select(m.User).where(m.User.id.in_(actor_ids))).all()} if actor_ids else {}
    return [{"id": r.id, "actor": actors.get(r.actor_id, "System"), "action": r.action,
             "entity_type": r.entity_type, "entity_id": r.entity_id, "metadata": r.metadata_json,
             "created_at": iso(r.created_at)} for r in rows]


# ---------- secure global search ----------
@router.get("/search")
def search(q: str, workspace: str | None = None, db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    term = f"%{q.strip()}%"; results = []
    if len(q.strip()) < 2: return results
    family_stmt = select(m.ProductFamily).where(or_(m.ProductFamily.name.ilike(term), m.ProductFamily.brand.ilike(term))).limit(6)
    for family in db.scalars(family_stmt).all():
        from .media_access import catalogue_visible, project_product_visible
        family_allowed = user.role in ADMIN_ROLES or (
            family.workspace in (user.workspaces or []) and (
                catalogue_visible(db, user, family.workspace) or
                any(project_product_visible(db, user, [variant.id], family.workspace) for variant in family.variants)
            )
        )
        if family_allowed:
            results.append({"type": "product_family", "id": family.id, "label": family.name,
                            "sub": f"{family.brand} · {family.category.name}", "workspace": family.workspace})
    product_stmt = select(m.Product).where(or_(m.Product.name.ilike(term), m.Product.sku.ilike(term))).limit(6)
    for p in db.scalars(product_stmt).all():
        from .media_access import catalogue_visible, project_product_visible
        product_allowed = user.role in ADMIN_ROLES or (
            p.workspace in (user.workspaces or []) and (
                catalogue_visible(db, user, p.workspace) or project_product_visible(db, user, [p.id], p.workspace)
            )
        )
        if product_allowed:
            results.append({"type": "product", "id": p.family_id or p.id,
                            "variant_id": p.id, "label": p.name, "sub": p.sku, "workspace": p.workspace})
    allowed = accessible_project_ids(db, user)
    if user.role in ADMIN_ROLES:
        customer_stmt = select(m.Customer).where(m.Customer.company_name.ilike(term))
        if user.role == "ADMIN":
            customer_stmt = customer_stmt.where(or_(m.Customer.created_by_id == user.id,
                m.Customer.id.in_(select(m.Project.customer_id).where(m.Project.id.in_(allowed)))))
        for c in db.scalars(customer_stmt.limit(5)).all():
            results.append({"type": "customer", "id": c.id, "label": c.company_name, "sub": c.city})
    for p in db.scalars(select(m.Project).where(m.Project.name.ilike(term), m.Project.id.in_(allowed)).limit(5)).all():
        results.append({"type": "project", "id": p.id, "customer_id": p.customer_id,
                        "label": p.name, "sub": p.customer.company_name})
    building_stmt = select(m.Building).join(m.Project).where(
        m.Building.name.ilike(term), m.Building.project_id.in_(allowed)
    ).limit(5)
    for building in db.scalars(building_stmt).all():
        results.append({"type": "building", "id": building.id, "project_id": building.project_id,
                        "customer_id": building.project.customer_id, "label": building.name,
                        "sub": building.project.name})
    room_stmt = select(m.Room).join(m.Floor).join(m.Building).join(m.Project).where(
        m.Room.name.ilike(term), m.Building.project_id.in_(allowed)
    ).limit(5)
    for room in db.scalars(room_stmt).all():
        building = room.floor.building
        results.append({"type": "room", "id": room.id, "floor_id": room.floor_id,
                        "building_id": building.id, "project_id": building.project_id,
                        "customer_id": building.project.customer_id, "label": room.name,
                        "sub": f"{room.floor.name} · {building.name}"})
    for i in db.scalars(select(m.Inquiry).where(or_(m.Inquiry.number.ilike(term), m.Inquiry.project_id.in_(
            select(m.Project.id).where(m.Project.name.ilike(term)))), m.Inquiry.project_id.in_(allowed)).limit(5)).all():
        results.append({"type": "inquiry", "id": i.id, "project_id": i.project_id,
                        "customer_id": i.customer_id, "label": i.number,
                        "sub": i.project.name, "workspace": i.workspace})
    for obj, typ, model, num_col, pid_col in [
        (m.Quotation, "quotation", m.Quotation, m.Quotation.number, m.Quotation.project_id),
        (m.Order, "order", m.Order, m.Order.number, m.Order.project_id),
        (m.Invoice, "invoice", m.Invoice, m.Invoice.number, m.Invoice.project_id),
    ]:
        for row in db.scalars(select(model).where(num_col.ilike(term), pid_col.in_(allowed)).limit(5)).all():
            results.append({"type": typ, "id": row.id, "label": row.number,
                            "project_id": row.project_id, "customer_id": row.customer_id,
                            "sub": row.project.name if getattr(row, "project", None) else "", "workspace": row.workspace})
    workspace = workspace or getattr(user, "_active_workspace", None)
    if workspace: ensure_workspace(user, workspace.upper())
    permitted = []
    for result in results:
        if result.get("workspace") and (result["workspace"] not in (user.workspaces or []) and user.role not in ADMIN_ROLES): continue
        if workspace and result.get("workspace") and result["workspace"] != workspace.upper(): continue
        if result["type"] in {"product", "product_family"}:
            from .media_access import catalogue_visible, project_product_visible
            try:
                if not catalogue_visible(db, user, result["workspace"]):
                    if result["type"] == "product":
                        if not result.get("variant_id") or not project_product_visible(db, user, [result["variant_id"]], result["workspace"]): continue
                    else:
                        family = db.get(m.ProductFamily, result["id"])
                        if not family or not any(project_product_visible(db, user, [variant.id], family.workspace) for variant in family.variants): continue
            except HTTPException: continue
        if result.get("project_id"):
            try:
                ensure_project_access(db, user, result["project_id"])
                if result["type"] == "building": ensure_building_access(db, user, result["project_id"], result["id"])
                if result["type"] == "room": ensure_building_access(db, user, result["project_id"], result["building_id"])
                table = {"inquiry": m.Inquiry, "quotation": m.Quotation, "order": m.Order, "invoice": m.Invoice}.get(result["type"])
                if table:
                    row = db.get(table, result["id"])
                    ensure_record_access(db, user, row)
                    if table is not m.Inquiry and not can_view_commercial(db, user, result["project_id"]): continue
            except HTTPException: continue
        permitted.append(result)
    return permitted[:25]
