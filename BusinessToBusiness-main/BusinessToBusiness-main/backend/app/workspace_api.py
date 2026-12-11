from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, EmailStr, Field, ConfigDict
from sqlalchemy import desc, func, or_, select
from sqlalchemy.orm import Session, selectinload

from . import models as m
from .api import (
    admin_required,
    can_view_commercial,
    can_view_prices,
    customer_out,
    can_manage_customer,
    ensure_building_access,
    ensure_project_access,
    invoice_out,
    order_out,
    partner_out,
    product_out,
    project_basic,
    project_user_out,
    project_permissions,
    filter_records,
    membership_workspaces,
    ensure_project_application,
    quote_out,
    require_project_permission,
)
from .db import get_db
from .deps import get_current_user, require_csrf, ensure_workspace
from .services import audit

router = APIRouter(prefix="/api/v1", tags=["project workspace"])
ADMIN_ROLES = {"ADMIN", "SUPER_ADMIN"}


class CustomerPatch(BaseModel):
    company_name: str | None = Field(default=None, min_length=1, max_length=180)
    contact_person: str | None = Field(default=None, max_length=120)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=60)
    gstin: str | None = Field(default=None, max_length=32)
    address: str | None = None
    city: str | None = Field(default=None, max_length=100)
    state: str | None = Field(default=None, max_length=100)
    status: str | None = None


class ProjectPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=180)
    address: str | None = None
    city: str | None = Field(default=None, max_length=100)
    state: str | None = Field(default=None, max_length=100)
    status: str | None = None
    owner_id: str | None = None
    notes: str | None = None


class BuildingIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    code: str | None = Field(default=None, max_length=60)
    building_type: str | None = Field(default=None, max_length=80)
    address: str | None = None
    status: str = "ACTIVE"
    planned_floors: int = Field(default=1, ge=0, le=500)


class BuildingPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    code: str | None = Field(default=None, max_length=60)
    building_type: str | None = Field(default=None, max_length=80)
    address: str | None = None
    status: str | None = None
    planned_floors: int | None = Field(default=None, ge=0, le=500)


class BoardIn(BaseModel):
    floor_id: str
    room_id: str | None = None
    name: str = Field(min_length=1, max_length=140)
    code: str | None = Field(default=None, max_length=80)
    board_type: str = Field(min_length=1, max_length=100)
    system: str = "MIXED"
    quantity: int = Field(default=1, gt=0)
    notes: str | None = None


class RoomProductIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    product_id: str
    workspace: str | None = None
    quantity: Decimal = Field(gt=0)
    notes: str | None = None
    linked_inquiry_id: str | None = None


class RoomProductPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    product_id: str | None = None
    quantity: Decimal | None = Field(default=None, gt=0)
    notes: str | None = None
    approval_status: str | None = None


class ProposalIn(BaseModel):
    product_id: str
    quantity: Decimal = Field(gt=0)
    notes: str | None = None
    recommendation: str | None = None
    send_to_customer: bool = True
    linked_inquiry_id: str | None = None


class ProposalDecision(BaseModel):
    decision: str = Field(pattern="^(APPROVED|REJECTED)$")
    comment: str | None = None


def _iso(value):
    return value.isoformat() if value else None


def _room_scope(db: Session, room_id: str) -> tuple[m.Room, m.Floor, m.Building, m.Project]:
    room = db.scalar(select(m.Room).options(
        selectinload(m.Room.floor).selectinload(m.Floor.building).selectinload(m.Building.project)
    ).where(m.Room.id == room_id))
    if not room or room.status != "ACTIVE":
        raise HTTPException(404, "Room not found")
    floor = room.floor
    building = floor.building
    project = building.project
    return room, floor, building, project


def _board_out(board: m.MainBoard) -> dict:
    return {"id": board.id, "project_id": board.project_id, "building_id": board.building_id,
            "floor_id": board.floor_id, "room_id": board.room_id, "name": board.name,
            "code": board.code, "board_type": board.board_type, "system": board.system,
            "quantity": board.quantity, "notes": board.notes,
            "created_at": _iso(board.created_at), "updated_at": _iso(board.updated_at)}


def _room_product_out(item: m.RoomProduct, user: m.User) -> dict:
    from sqlalchemy.orm import object_session
    db = object_session(item)
    return {"id": item.id, "project_id": item.project_id, "building_id": item.building_id,
            "floor_id": item.floor_id, "room_id": item.room_id,
            "product": product_out(item.product, include_price=can_view_prices(db, user, item.project_id), include_internal=user.role in ADMIN_ROLES),
            "quantity": float(item.quantity), "unit": item.unit, "notes": item.notes,
            "approval_status": item.approval_status, "source": item.source,
            "linked_inquiry_id": item.linked_inquiry_id,
            "created_at": _iso(item.created_at), "updated_at": _iso(item.updated_at)}


def _proposal_out(item: m.ProductProposal, user: m.User) -> dict:
    return {"id": item.id, "customer_id": item.customer_id, "project_id": item.project_id,
            "building_id": item.building_id, "floor_id": item.floor_id, "room_id": item.room_id,
            "product_family_id": item.product_family_id,
            "product": product_out(item.product, include_price=user.role in ADMIN_ROLES),
            "quantity": float(item.quantity), "unit": item.unit, "notes": item.notes,
            "recommendation": item.recommendation, "customer_comment": item.customer_comment,
            "status": item.status, "proposed_by": item.proposed_by, "proposed_at": _iso(item.proposed_at),
            "sent_at": _iso(item.sent_at), "withdrawn_at": _iso(item.withdrawn_at),
            "decided_by": item.decided_by, "decided_at": _iso(item.decided_at),
            "linked_inquiry_id": item.linked_inquiry_id}


def _legacy_room_products(db: Session, room_id: str, project_id: str, user: m.User) -> list[dict]:
    rows = db.scalars(select(m.RoomRequirement).join(m.Inquiry).options(
        selectinload(m.RoomRequirement.product).selectinload(m.Product.category),
        selectinload(m.RoomRequirement.product).selectinload(m.Product.family).selectinload(m.ProductFamily.media),
        selectinload(m.RoomRequirement.product).selectinload(m.Product.media),
    ).where(
        m.RoomRequirement.room_id == room_id,
        m.Inquiry.project_id == project_id,
    ).order_by(desc(m.Inquiry.updated_at), desc(m.RoomRequirement.id))).unique().all()
    # Existing deployments stored room selections per inquiry. For the current room
    # view, use the latest row for each exact variant instead of adding historical BOQs.
    seen: set[str] = set()
    result: list[dict] = []
    for row in rows:
        active = getattr(user, "_active_workspace", None)
        if active and row.product.workspace != active: continue
        grants = membership_workspaces(db, user, project_id)
        if grants is not None and row.product.workspace not in grants: continue
        if row.product.workspace in (row.room.selections_initialized or []): continue
        if row.product_id in seen:
            continue
        seen.add(row.product_id)
        result.append({"id": f"legacy:{row.id}", "project_id": project_id,
                       "building_id": row.room.floor.building_id, "floor_id": row.room.floor_id,
                       "room_id": room_id, "product": product_out(row.product, can_view_prices(db, user, project_id), include_internal=user.role in ADMIN_ROLES),
                       "quantity": float(row.quantity), "unit": row.unit, "notes": row.notes,
                       "approval_status": "ADDED", "source": "INQUIRY",
                       "linked_inquiry_id": row.inquiry_id, "created_at": None, "updated_at": None})
    return result


def _upsert_room_product(db: Session, room: m.Room, floor: m.Floor, building: m.Building,
                         project: m.Project, product: m.Product, quantity: Decimal,
                         notes: str | None, status: str, source: str, actor_id: str,
                         linked_inquiry_id: str | None) -> m.RoomProduct:
    existing = db.scalar(select(m.RoomProduct).where(
        m.RoomProduct.room_id == room.id, m.RoomProduct.product_id == product.id
    ).with_for_update())
    if existing:
        existing.quantity = Decimal(existing.quantity) + quantity
        existing.notes = notes if notes is not None else existing.notes
        existing.approval_status = status
        existing.source = source
        existing.updated_by = actor_id
        if linked_inquiry_id:
            existing.linked_inquiry_id = linked_inquiry_id
        return existing
    item = m.RoomProduct(project_id=project.id, building_id=building.id, floor_id=floor.id,
                         room_id=room.id, product_id=product.id, quantity=quantity,
                         unit=product.unit, notes=notes, approval_status=status, source=source,
                         linked_inquiry_id=linked_inquiry_id, created_by=actor_id, updated_by=actor_id)
    db.add(item); db.flush(); return item


def _sync_requirement(db: Session, inquiry_id: str | None, room: m.Room, product: m.Product,
                      quantity: Decimal, notes: str | None) -> None:
    if not inquiry_id:
        return
    inquiry = db.get(m.Inquiry, inquiry_id)
    if not inquiry or inquiry.project_id != room.floor.building.project_id:
        raise HTTPException(422, "Linked inquiry does not belong to this room's project")
    _draft_inquiry(db, inquiry.id, room.floor.building.project, room.floor.building, product.workspace)
    requirement = db.scalar(select(m.RoomRequirement).where(
        m.RoomRequirement.inquiry_id == inquiry.id,
        m.RoomRequirement.room_id == room.id,
        m.RoomRequirement.product_id == product.id,
    ).with_for_update())
    if requirement:
        requirement.quantity = Decimal(requirement.quantity) + quantity
        requirement.notes = notes if notes is not None else requirement.notes
    else:
        db.add(m.RoomRequirement(inquiry_id=inquiry.id, room_id=room.id, product_id=product.id,
                                 quantity=quantity, unit=product.unit, notes=notes))


@router.patch("/customers/{customer_id}", dependencies=[Depends(require_csrf)])
def update_customer(customer_id: str, body: CustomerPatch, db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    admin_required(user)
    customer = db.get(m.Customer, customer_id)
    if not customer:
        raise HTTPException(404, "Customer not found")
    if user.role == "ADMIN" and not can_manage_customer(db, user, customer_id):
        raise HTTPException(403, "Customer belongs to another administrator")
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(customer, field, value.upper() if field == "status" and value else value)
    audit(db, user.id, "customer.updated", "customer", customer.id)
    db.commit(); return customer_out(customer)


@router.patch("/projects/{project_id}", dependencies=[Depends(require_csrf)])
def update_project(project_id: str, body: ProjectPatch, db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    admin_required(user)
    project = db.get(m.Project, project_id)
    if not project:
        raise HTTPException(404, "Project not found")
    ensure_project_access(db, user, project_id)
    data = body.model_dump(exclude_unset=True)
    if "owner_id" in data:
        if user.role != "SUPER_ADMIN":
            raise HTTPException(403, "Only the super admin can transfer project ownership")
        target = db.get(m.User, data.get("owner_id")) if data.get("owner_id") else None
        if data.get("owner_id") and (not target or target.role not in {"ADMIN", "SUPER_ADMIN"} or target.status != "ACTIVE"):
            raise HTTPException(422, "Project owner must be an active administrator")
    for field, value in data.items():
        setattr(project, field, value.upper() if field == "status" and value else value)
    audit(db, user.id, "project.updated", "project", project.id)
    db.commit(); return project_basic(project)


@router.delete("/projects/{project_id}", dependencies=[Depends(require_csrf)])
def delete_project(project_id: str, db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    admin_required(user)
    project = db.get(m.Project, project_id)
    if not project or project.status == "ARCHIVED":
        raise HTTPException(404, "Project not found")
    ensure_project_access(db, user, project_id)
    project.status = "ARCHIVED"
    audit(db, user.id, "project.archived", "project", project.id, {"name": project.name})
    db.commit()
    return {"ok": True}


@router.get("/projects/{project_id}/buildings")
def project_buildings(project_id: str, db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    project = db.get(m.Project, project_id)
    if not project:
        raise HTTPException(404, "Project not found")
    ensure_project_access(db, user, project.id)
    scoped_building = None if user.role in ADMIN_ROLES else db.scalar(select(m.ProjectUser.building_id).where(
        m.ProjectUser.project_id == project.id, m.ProjectUser.user_id == user.id, m.ProjectUser.status == "ACTIVE"))
    buildings = db.scalars(select(m.Building).where(m.Building.project_id == project.id).order_by(m.Building.sort_order, m.Building.name)).all()
    if scoped_building:
        buildings = [building for building in buildings if building.id == scoped_building]
    from .api import project_structure, membership_workspaces
    structure = project_structure(db, project.id, include_price=False, workspace=getattr(user, "_active_workspace", None), building_id=scoped_building, user_workspace_filter=membership_workspaces(db, user, project.id))
    by_id = {b.id: b for b in buildings}
    result = [{**{key: value for key, value in row.items() if key != "floors"}, "planned_floors": by_id[row["id"]].planned_floors, "updated_at": _iso(by_id[row["id"]].updated_at)} for row in structure]
    return result


@router.post("/projects/{project_id}/buildings", dependencies=[Depends(require_csrf)])
def create_building(project_id: str, body: BuildingIn, db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    admin_required(user)
    project = db.get(m.Project, project_id)
    if not project:
        raise HTTPException(404, "Project not found")
    next_order = db.scalar(select(func.coalesce(func.max(m.Building.sort_order), -1)).where(m.Building.project_id == project.id)) + 1
    building = m.Building(project_id=project.id, sort_order=next_order,
                          **body.model_dump(exclude={"status"}), status=body.status.upper())
    db.add(building); db.flush()
    audit(db, user.id, "building.created", "building", building.id, {"project_id": project.id})
    db.commit(); return {"id": building.id, "project_id": project.id, "name": building.name}


@router.patch("/projects/{project_id}/buildings/{building_id}", dependencies=[Depends(require_csrf)])
def update_building(project_id: str, building_id: str, body: BuildingPatch, db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    admin_required(user)
    building = db.get(m.Building, building_id)
    if not building:
        raise HTTPException(404, "Building not found")
    if building.project_id != project_id:
        raise HTTPException(404, "Building not found in this project")
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(building, field, value.upper() if field == "status" and value else value)
    audit(db, user.id, "building.updated", "building", building.id)
    db.commit(); return {"id": building.id, "project_id": building.project_id, "name": building.name,
                         "code": building.code, "building_type": building.building_type,
                         "address": building.address, "status": building.status}


@router.get("/projects/{project_id}/buildings/{building_id}")
def building_detail(project_id: str, building_id: str, workspace: str | None = None, db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    project = db.scalar(select(m.Project).options(selectinload(m.Project.customer), selectinload(m.Project.partner), selectinload(m.Project.owner)).where(m.Project.id == project_id))
    if not project:
        raise HTTPException(404, "Project not found")
    ensure_project_access(db, user, project.id)
    show_commercial = can_view_commercial(db, user, project.id)
    show_prices = can_view_prices(db, user, project.id)
    building = db.get(m.Building, building_id)
    if not building or building.project_id != project.id:
        raise HTTPException(404, "Building not found in this project")
    ensure_building_access(db, user, project.id, building.id)
    floors = db.scalars(select(m.Floor).where(m.Floor.building_id == building.id, m.Floor.status == "ACTIVE").order_by(m.Floor.sort_order, m.Floor.name)).all()
    floor_ids = [floor.id for floor in floors]
    rooms = db.scalars(select(m.Room).where(m.Room.floor_id.in_(floor_ids), m.Room.status == "ACTIVE").order_by(m.Room.sort_order, m.Room.name)).all() if floor_ids else []
    boards = db.scalars(select(m.MainBoard).where(m.MainBoard.building_id == building.id).order_by(m.MainBoard.floor_id, m.MainBoard.name)).all()
    active = (workspace or getattr(user, "_active_workspace", None) or "").upper() or None
    if active:
        from .deps import ensure_workspace
        ensure_workspace(user, active)
    room_product_stmt = select(m.RoomProduct).join(m.Product).options(
        selectinload(m.RoomProduct.product).selectinload(m.Product.category),
        selectinload(m.RoomProduct.product).selectinload(m.Product.family).selectinload(m.ProductFamily.media),
        selectinload(m.RoomProduct.product).selectinload(m.Product.media),
    ).where(m.RoomProduct.building_id == building.id)
    if active: room_product_stmt = room_product_stmt.where(m.Product.workspace == active)
    room_products = db.scalars(room_product_stmt).unique().all()
    grants = membership_workspaces(db, user, project.id)
    if grants is not None: room_products = [item for item in room_products if item.product.workspace in grants]
    room_map: dict[str, list[m.RoomProduct]] = defaultdict(list)
    for item in room_products:
        room_map[item.room_id].append(item)
    boards_by_floor: dict[str, list[m.MainBoard]] = defaultdict(list)
    for board in boards:
        boards_by_floor[board.floor_id].append(board)
    rooms_by_floor: dict[str, list[m.Room]] = defaultdict(list)
    for room in rooms:
        rooms_by_floor[room.floor_id].append(room)
    floor_rows = []
    unique: set[str] = set()
    total_quantity = Decimal("0")
    for floor in floors:
        room_rows = []
        for room in rooms_by_floor[floor.id]:
            items = [_room_product_out(item, user) for item in room_map.get(room.id, [])]
            selected_scopes = {item["product"]["workspace"] for item in items}
            items += [item for item in _legacy_room_products(db, room.id, project.id, user) if item["product"]["workspace"] not in selected_scopes]
            unique.update(item["product"]["id"] for item in items)
            qty = sum((Decimal(str(item["quantity"])) for item in items), Decimal("0"))
            total_quantity += qty
            thumbs = [item["product"].get("primary_image_url") for item in items if item["product"].get("primary_image_url")][:3]
            room_boards = [board for board in boards_by_floor[floor.id] if board.room_id == room.id]
            room_rows.append({"id": room.id, "parent_room_id": room.parent_room_id, "name": room.name, "room_type": room.room_type,
                              "area": float(room.area) if room.area is not None else None,
                              "occupancy": room.occupancy, "notes": room.notes,
                              "requirements": items,
                              "main_board_count": sum(board.quantity for board in room_boards),
                              "unique_product_count": len(items), "product_quantity": float(qty),
                              "configuration_status": "CONFIGURED" if items else "NOT_CONFIGURED",
                              "product_thumbnails": thumbs})
        floor_rows.append({"id": floor.id, "name": floor.name, "sort_order": floor.sort_order,
                           "room_count": len(room_rows),
                           "main_board_count": sum(board.quantity for board in boards_by_floor[floor.id]),
                           "unique_product_count": len({item.product_id for room in rooms_by_floor[floor.id] for item in room_map.get(room.id, [])}),
                           "product_quantity": sum(room["product_quantity"] for room in room_rows),
                           "configuration_status": "CONFIGURED" if room_rows and all(room["configuration_status"] == "CONFIGURED" for room in room_rows) else "IN_PROGRESS",
                           "rooms": room_rows})
    inquiry_stmt = select(m.Inquiry).where(m.Inquiry.project_id == project.id, or_(m.Inquiry.building_id == building.id, m.Inquiry.is_project_wide.is_(True)))
    if active: inquiry_stmt = inquiry_stmt.where(m.Inquiry.workspace == active)
    inquiries = filter_records(db, user, db.scalars(inquiry_stmt.order_by(desc(m.Inquiry.created_at))).all())
    inquiry_ids = [item.id for item in inquiries]
    quotations = db.scalars(select(m.Quotation).where(m.Quotation.inquiry_id.in_(inquiry_ids)).order_by(desc(m.Quotation.quotation_date))).all() if inquiry_ids else []
    quote_ids = [item.id for item in quotations]
    orders = db.scalars(select(m.Order).where(m.Order.quotation_id.in_(quote_ids)).order_by(desc(m.Order.order_date))).all() if quote_ids else []
    order_ids = [item.id for item in orders]
    invoices = db.scalars(select(m.Invoice).where(m.Invoice.order_id.in_(order_ids)).order_by(desc(m.Invoice.invoice_date))).all() if order_ids else []
    project_users = db.scalar(select(func.count(m.ProjectUser.id)).where(m.ProjectUser.project_id == project.id, m.ProjectUser.status == "ACTIVE")) or 0
    quotations = filter_records(db, user, quotations)
    orders = filter_records(db, user, orders)
    invoices = filter_records(db, user, invoices)
    outstanding = sum((Decimal(inv.grand_total) for inv in invoices if inv.status not in {"PAID", "CANCELLED"}), Decimal("0"))
    return {
        "permissions": sorted(project_permissions(db, user, project.id)),
        "customer": customer_out(project.customer),
        "project": {**project_basic(project), "owner": {"id": project.owner.id, "name": project.owner.name} if project.owner else None,
                    "partner": partner_out(project.partner), "created_at": _iso(project.created_at), "updated_at": _iso(project.updated_at)},
        "building": {"id": building.id, "project_id": building.project_id, "name": building.name,
                     "code": building.code, "building_type": building.building_type,
                     "address": building.address, "status": building.status,
                     "planned_floors": building.planned_floors,
                     "created_at": _iso(building.created_at), "updated_at": _iso(building.updated_at)},
        "stats": {"floors": len(floors), "rooms": len(rooms), "main_boards": sum(board.quantity for board in boards),
                  "unique_products": len(unique), "product_quantity": float(total_quantity),
                  "users": int(project_users), "open_inquiries": len([i for i in inquiries if i.status not in {"COMPLETED", "CANCELLED"}]),
                  "active_quotation": next((q.status for q in quotations if q.status in {"DRAFT", "SENT", "ACCEPTED"}), None),
                  "order_status": orders[0].status if orders else None,
                  "invoice_status": invoices[0].status if invoices else None,
                  "outstanding": float(outstanding) if show_prices and show_commercial else None},
        "floors": floor_rows,
        "main_boards": [_board_out(board) for board in boards],
        "inquiries": [{"id": i.id, "number": i.number, "status": i.status,
                       "created_at": _iso(i.created_at), "building_scope": building.name if i.building_id else "Project-wide"} for i in inquiries],
        "quotations": [quote_out(q, db, False, show_prices) for q in quotations] if show_commercial else [],
        "orders": [order_out(o, db, False, show_prices) for o in orders] if show_commercial else [],
        "invoices": [invoice_out(inv, db, show_prices) for inv in invoices] if show_commercial else [],
    }


@router.get("/buildings/{building_id}/floors")
def building_floors(building_id: str, db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    building = db.get(m.Building, building_id)
    if not building:
        raise HTTPException(404, "Building not found")
    ensure_project_access(db, user, building.project_id)
    ensure_building_access(db, user, building.project_id, building.id)
    return [{"id": floor.id, "building_id": floor.building_id, "name": floor.name, "sort_order": floor.sort_order}
            for floor in db.scalars(select(m.Floor).where(m.Floor.building_id == building.id, m.Floor.status == "ACTIVE").order_by(m.Floor.sort_order)).all()]


@router.get("/floors/{floor_id}/rooms")
def floor_rooms(floor_id: str, db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    floor = db.get(m.Floor, floor_id)
    if not floor:
        raise HTTPException(404, "Floor not found")
    ensure_project_access(db, user, floor.building.project_id)
    ensure_building_access(db, user, floor.building.project_id, floor.building_id)
    return [{"id": room.id, "floor_id": room.floor_id, "parent_room_id": room.parent_room_id, "name": room.name,
             "room_type": room.room_type, "area": float(room.area) if room.area is not None else None,
             "occupancy": room.occupancy, "notes": room.notes}
            for room in db.scalars(select(m.Room).where(m.Room.floor_id == floor.id, m.Room.status == "ACTIVE").order_by(m.Room.sort_order, m.Room.name)).all()]


@router.get("/rooms/{room_id}")
def room_detail(room_id: str, db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    room, floor, building, project = _room_scope(db, room_id)
    ensure_project_access(db, user, project.id)
    ensure_building_access(db, user, project.id, building.id)
    selections = db.scalars(select(m.RoomProduct).options(
        selectinload(m.RoomProduct.product).selectinload(m.Product.category),
        selectinload(m.RoomProduct.product).selectinload(m.Product.family).selectinload(m.ProductFamily.media),
        selectinload(m.RoomProduct.product).selectinload(m.Product.media),
    ).where(m.RoomProduct.room_id == room.id).order_by(m.RoomProduct.created_at)).unique().all()
    active = getattr(user, "_active_workspace", None)
    grants = membership_workspaces(db, user, project.id)
    products = [_room_product_out(item, user) for item in selections if (not active or item.product.workspace == active) and (grants is None or item.product.workspace in grants)]
    selected_scopes = {item["product"]["workspace"] for item in products}
    products += [item for item in _legacy_room_products(db, room.id, project.id, user) if item["product"]["workspace"] not in selected_scopes]
    boards = db.scalars(select(m.MainBoard).where(or_(m.MainBoard.room_id == room.id,
                                                      (m.MainBoard.floor_id == floor.id) & (m.MainBoard.room_id.is_(None)))).order_by(m.MainBoard.name)).all()
    proposals_stmt = select(m.ProductProposal).options(
        selectinload(m.ProductProposal.product).selectinload(m.Product.category),
        selectinload(m.ProductProposal.product).selectinload(m.Product.family).selectinload(m.ProductFamily.media),
        selectinload(m.ProductProposal.product).selectinload(m.Product.media),
    ).where(m.ProductProposal.room_id == room.id)
    if user.role not in ADMIN_ROLES:
        proposals_stmt = proposals_stmt.where(m.ProductProposal.status.in_(["PENDING_CUSTOMER", "APPROVED", "REJECTED"]))
    proposals = db.scalars(proposals_stmt.order_by(desc(m.ProductProposal.created_at))).unique().all()
    return {"permissions": sorted(project_permissions(db, user, project.id)), "customer": customer_out(project.customer), "project": project_basic(project),
            "building": {"id": building.id, "name": building.name},
            "floor": {"id": floor.id, "name": floor.name},
            "room": {"id": room.id, "parent_room_id": room.parent_room_id, "name": room.name, "room_type": room.room_type,
                     "area": float(room.area) if room.area is not None else None,
                     "occupancy": room.occupancy, "notes": room.notes,
                     "configuration_status": "CONFIGURED" if products else "NOT_CONFIGURED"},
            "products": products, "main_boards": [_board_out(board) for board in boards],
            "proposals": [_proposal_out(item, user) for item in proposals if (not active or item.product.workspace == active) and (grants is None or item.product.workspace in grants)]}


@router.get("/rooms/{room_id}/products")
def room_products(room_id: str, db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    return room_detail(room_id, db, user)["products"]


def _authorize_room_edit(db, user, room_id):
    room, floor, building, project = _room_scope(db, room_id)
    if user.role == "USER":
        raise HTTPException(403, "Customer accounts are view-only for room products")
    ensure_building_access(db, user, project.id, building.id)
    require_project_permission(db, user, project.id, "room_products.manage")
    if room.status != "ACTIVE" or floor.status != "ACTIVE" or building.status != "ACTIVE" or project.status != "ACTIVE":
        raise HTTPException(409, "Room's project structure is archived")
    return room, floor, building, project


def _product_for_room(db, user, project, product_id, workspace=None):
    product = db.get(m.Product, product_id)
    if not product or product.status != "ACTIVE": raise HTTPException(422, "Product variant is unavailable")
    ensure_workspace(user, product.workspace)
    active = workspace or getattr(user, "_active_workspace", None)
    if active and product.workspace != active.upper(): raise HTTPException(422, "Cross-application product selection is not allowed")
    from .api import membership_workspaces
    grants = membership_workspaces(db, user, project.id)
    if grants is not None and product.workspace not in grants: raise HTTPException(403, "Application is outside this project assignment")
    if product.workspace not in (project.workspace_scope or []): raise HTTPException(422, "Product application is outside this project")
    from .media_access import require_catalogue
    require_catalogue(db, user, product.workspace)
    return product


def _draft_inquiry(db, inquiry_id, project, building, workspace):
    if not inquiry_id: return None
    inquiry = db.get(m.Inquiry, inquiry_id)
    if not inquiry or inquiry.project_id != project.id or (inquiry.building_id and inquiry.building_id != building.id):
        raise HTTPException(422, "Linked inquiry does not belong to this room")
    if inquiry.workspace != workspace: raise HTTPException(422, "Cross-application inquiry link is not allowed")
    if inquiry.status != "DRAFT" or db.scalar(select(m.Quotation.id).where(m.Quotation.inquiry_id == inquiry.id).limit(1)):
        raise HTTPException(409, "This selection is locked by a submitted inquiry or quotation. Use the established inquiry revision process.")
    return inquiry


def _initialize_selections(db, user, room, floor, building, project, workspace):
    if workspace in (room.selections_initialized or []): return
    # Materialize all latest variants together, so adding one never hides the others.
    rows = db.scalars(select(m.RoomRequirement).join(m.Inquiry).join(m.Product).where(
        m.RoomRequirement.room_id == room.id, m.Inquiry.project_id == project.id, m.Product.workspace == workspace
    ).order_by(desc(m.Inquiry.updated_at), desc(m.RoomRequirement.id))).all()
    seen = set()
    for row in rows:
        if row.product_id in seen: continue
        seen.add(row.product_id)
        existing = db.scalar(select(m.RoomProduct).where(m.RoomProduct.room_id == room.id, m.RoomProduct.product_id == row.product_id))
        if not existing:
            _draft_inquiry(db, row.inquiry_id, project, building, workspace)
            db.add(m.RoomProduct(project_id=project.id, building_id=building.id, floor_id=floor.id, room_id=room.id,
                product_id=row.product_id, quantity=row.quantity, unit=row.unit, notes=row.notes, linked_inquiry_id=row.inquiry_id,
                source="INQUIRY", created_by=user.id, updated_by=user.id))
    room.selections_initialized = sorted(set(room.selections_initialized or []) | {workspace})
    db.flush()


def _selection(db, user, room_id, selection_id):
    room, floor, building, project = _authorize_room_edit(db, user, room_id)
    if selection_id.startswith("legacy:"):
        row = db.get(m.RoomRequirement, selection_id[7:])
        if not row or row.room_id != room.id: raise HTTPException(404, "Room product not found")
        _product_for_room(db, user, project, row.product_id)
        _initialize_selections(db, user, room, floor, building, project, row.product.workspace)
        item = db.scalar(select(m.RoomProduct).where(m.RoomProduct.room_id == room.id, m.RoomProduct.product_id == row.product_id))
    else: item = db.get(m.RoomProduct, selection_id)
    if not item or item.room_id != room.id or item.project_id != project.id:
        raise HTTPException(404, "Room product not found")
    ensure_project_application(db, user, project.id, item.product.workspace)
    _draft_inquiry(db, item.linked_inquiry_id, project, building, item.product.workspace)
    _initialize_selections(db, user, room, floor, building, project, item.product.workspace)
    return room, project, item


def _replace_requirement(db, item, old_product_id=None, remove=False):
    if not item.linked_inquiry_id: return
    row = db.scalar(select(m.RoomRequirement).where(m.RoomRequirement.inquiry_id == item.linked_inquiry_id,
        m.RoomRequirement.room_id == item.room_id, m.RoomRequirement.product_id == (old_product_id or item.product_id)))
    if remove:
        if row: db.delete(row)
    elif row:
        row.product_id = item.product_id; row.quantity = item.quantity; row.unit = item.unit; row.notes = item.notes
    else:
        db.add(m.RoomRequirement(inquiry_id=item.linked_inquiry_id, room_id=item.room_id, product_id=item.product_id,
            quantity=item.quantity, unit=item.unit, notes=item.notes))


@router.post("/rooms/{room_id}/products", dependencies=[Depends(require_csrf)])
def add_room_product(room_id: str, body: RoomProductIn, db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    room, floor, building, project = _authorize_room_edit(db, user, room_id)
    product = _product_for_room(db, user, project, body.product_id, body.workspace)
    if user.role not in ADMIN_ROLES and "linked_inquiry_id" in body.model_fields_set:
        raise HTTPException(422, "Customers cannot choose inquiry ownership")
    _draft_inquiry(db, body.linked_inquiry_id, project, building, product.workspace)
    _initialize_selections(db, user, room, floor, building, project, product.workspace)
    existing = db.scalar(select(m.RoomProduct).where(m.RoomProduct.room_id == room.id, m.RoomProduct.product_id == product.id))
    if existing: _draft_inquiry(db, existing.linked_inquiry_id, project, building, product.workspace)
    item = _upsert_room_product(db, room, floor, building, project, product, body.quantity,
        body.notes, "ADDED", "ADMIN_SELECTION" if user.role in ADMIN_ROLES else "CUSTOMER_SELECTION", user.id, body.linked_inquiry_id)
    _replace_requirement(db, item)
    audit(db, user.id, "room_product.added", "room", room.id, {"product_id": product.id, "quantity": float(body.quantity)})
    db.commit(); return _room_product_out(item, user)


@router.patch("/rooms/{room_id}/products/{selection_id}", dependencies=[Depends(require_csrf)])
def update_room_product(room_id: str, selection_id: str, body: RoomProductPatch, db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    room, project, item = _selection(db, user, room_id, selection_id)
    if user.role not in ADMIN_ROLES and "approval_status" in body.model_fields_set:
        raise HTTPException(422, "Customers cannot change administrative approval status")
    if "quantity" in body.model_fields_set and body.quantity is None: raise HTTPException(422, "Quantity must be positive")
    old_id = item.product_id
    if body.product_id and body.product_id != item.product_id:
        product = _product_for_room(db, user, project, body.product_id, item.product.workspace)
        duplicate = db.scalar(select(m.RoomProduct.id).where(m.RoomProduct.room_id == room.id, m.RoomProduct.product_id == product.id))
        if duplicate: raise HTTPException(409, "This variant is already selected; edit its quantity instead")
        item.product_id = product.id; item.product = product; item.unit = product.unit
    if body.quantity is not None: item.quantity = body.quantity
    if "notes" in body.model_fields_set: item.notes = body.notes
    if body.approval_status is not None: item.approval_status = body.approval_status.upper()
    item.updated_by = user.id
    _replace_requirement(db, item, old_id)
    audit(db, user.id, "room_product.updated", "room_product", item.id, {"room_id": room.id})
    db.commit(); return _room_product_out(item, user)


@router.delete("/rooms/{room_id}/products/{selection_id}", dependencies=[Depends(require_csrf)])
def delete_room_product(room_id: str, selection_id: str, db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    room, project, item = _selection(db, user, room_id, selection_id)
    _replace_requirement(db, item, remove=True)
    audit(db, user.id, "room_product.removed", "room_product", item.id, {"room_id": room.id})
    db.delete(item); db.commit(); return {"ok": True}


@router.post("/rooms/{room_id}/product-proposals", dependencies=[Depends(require_csrf)])
def create_proposal(room_id: str, body: ProposalIn, db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    admin_required(user)
    room, floor, building, project = _room_scope(db, room_id)
    product = db.get(m.Product, body.product_id)
    if not product or product.status != "ACTIVE":
        raise HTTPException(422, "Product variant is unavailable")
    now = datetime.now(timezone.utc)
    status = "PENDING_CUSTOMER" if body.send_to_customer else "DRAFT"
    proposal = m.ProductProposal(customer_id=project.customer_id, project_id=project.id,
                                 building_id=building.id, floor_id=floor.id, room_id=room.id,
                                 product_family_id=product.family_id, product_id=product.id,
                                 quantity=body.quantity, unit=product.unit, notes=body.notes,
                                 recommendation=body.recommendation,
                                 status=status, proposed_by=user.id,
                                 sent_at=now if body.send_to_customer else None,
                                 linked_inquiry_id=body.linked_inquiry_id)
    db.add(proposal); db.flush()
    audit(db, user.id, "product_proposal.created", "product_proposal", proposal.id,
          {"room_id": room.id, "product_id": product.id, "status": status})
    db.commit(); return _proposal_out(proposal, user)


@router.patch("/product-proposals/{proposal_id}/decision", dependencies=[Depends(require_csrf)])
def decide_proposal(proposal_id: str, body: ProposalDecision, db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    proposal = db.get(m.ProductProposal, proposal_id)
    if not proposal:
        raise HTTPException(404, "Product proposal not found")
    if user.role == "USER":
        raise HTTPException(403, "Customer accounts are view-only for product approvals")
    if user.role in ADMIN_ROLES:
        raise HTTPException(403, "A customer project user must approve or reject this proposal")
    require_project_permission(db, user, proposal.project_id, "proposals.decide")
    if proposal.status != "PENDING_CUSTOMER":
        raise HTTPException(409, "This proposal already has a final decision")
    room, floor, building, project = _room_scope(db, proposal.room_id)
    ensure_building_access(db, user, project.id, building.id)
    ensure_project_application(db, user, project.id, proposal.product.workspace)
    decision = body.decision.upper()
    proposal.decided_by = user.id
    proposal.decided_at = datetime.now(timezone.utc)
    proposal.customer_comment = body.comment
    if decision == "REJECTED":
        proposal.status = "REJECTED"
    else:
        proposal.status = "APPROVED"
        _upsert_room_product(db, room, floor, building, project, proposal.product,
                             Decimal(proposal.quantity), proposal.notes, proposal.status,
                             "CUSTOMER_APPROVAL",
                             user.id, proposal.linked_inquiry_id)
        _sync_requirement(db, proposal.linked_inquiry_id, room, proposal.product,
                          Decimal(proposal.quantity), proposal.notes)
    audit(db, user.id, "product_proposal.decided", "product_proposal", proposal.id, {"decision": decision})
    db.commit(); return _proposal_out(proposal, user)


@router.get("/product-proposals/pending")
def pending_proposals(project_id: str | None = None, db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    stmt = select(m.ProductProposal).options(
        selectinload(m.ProductProposal.product).selectinload(m.Product.category),
        selectinload(m.ProductProposal.product).selectinload(m.Product.family).selectinload(m.ProductFamily.media),
        selectinload(m.ProductProposal.product).selectinload(m.Product.media),
    ).where(m.ProductProposal.status == "PENDING_CUSTOMER")
    if project_id:
        ensure_project_access(db, user, project_id)
        stmt = stmt.where(m.ProductProposal.project_id == project_id)
    elif user.role not in ADMIN_ROLES:
        project_ids = db.scalars(select(m.ProjectUser.project_id).where(
            m.ProjectUser.user_id == user.id, m.ProjectUser.status == "ACTIVE"
        )).all()
        stmt = stmt.where(m.ProductProposal.project_id.in_(project_ids))
    results = []
    for item in db.scalars(stmt.order_by(desc(m.ProductProposal.sent_at))).unique().all():
        try:
            ensure_building_access(db, user, item.project_id, item.building_id)
            ensure_project_application(db, user, item.project_id, item.product.workspace)
        except HTTPException: continue
        results.append(_proposal_out(item, user))
    return results


@router.post("/product-proposals/{proposal_id}/withdraw", dependencies=[Depends(require_csrf)])
def withdraw_proposal(proposal_id: str, db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    admin_required(user)
    proposal = db.get(m.ProductProposal, proposal_id)
    if not proposal:
        raise HTTPException(404, "Product proposal not found")
    if proposal.status not in {"DRAFT", "PENDING_CUSTOMER"}:
        raise HTTPException(409, "Only draft or pending proposals can be withdrawn")
    proposal.status = "WITHDRAWN"; proposal.withdrawn_at = datetime.now(timezone.utc)
    audit(db, user.id, "product_proposal.withdrawn", "product_proposal", proposal.id)
    db.commit(); return _proposal_out(proposal, user)


@router.get("/projects/{project_id}/buildings/{building_id}/main-boards")
def building_boards(project_id: str, building_id: str, db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    building = db.get(m.Building, building_id)
    if not building or building.project_id != project_id:
        raise HTTPException(404, "Building not found in this project")
    ensure_project_access(db, user, project_id)
    ensure_building_access(db, user, project_id, building_id)
    return [_board_out(board) for board in db.scalars(select(m.MainBoard).where(m.MainBoard.building_id == building.id).order_by(m.MainBoard.name)).all()]


@router.post("/projects/{project_id}/buildings/{building_id}/main-boards", dependencies=[Depends(require_csrf)])
def create_board(project_id: str, building_id: str, body: BoardIn, db: Session = Depends(get_db), user: m.User = Depends(get_current_user)):
    admin_required(user)
    building = db.get(m.Building, building_id)
    floor = db.get(m.Floor, body.floor_id)
    if not building or building.project_id != project_id:
        raise HTTPException(404, "Building not found in this project")
    if not floor or floor.building_id != building.id:
        raise HTTPException(422, "Floor does not belong to this building")
    if body.room_id:
        room = db.get(m.Room, body.room_id)
        if not room or room.floor_id != floor.id:
            raise HTTPException(422, "Room does not belong to this floor")
    system = body.system.upper()
    if system not in {"LIGHTING", "AUTOMATION", "MIXED"}:
        raise HTTPException(422, "System must be LIGHTING, AUTOMATION, or MIXED")
    board = m.MainBoard(project_id=project_id, building_id=building_id,
                        **body.model_dump(exclude={"system"}), system=system)
    db.add(board); db.flush()
    audit(db, user.id, "main_board.created", "main_board", board.id)
    db.commit(); return _board_out(board)
