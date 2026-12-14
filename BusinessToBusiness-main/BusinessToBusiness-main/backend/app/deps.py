from fastapi import Cookie, Depends, Header, HTTPException, Request, status
from sqlalchemy.orm import Session
import jwt
from .db import get_db
from datetime import datetime, timezone
from .models import AuthSession, User
from .security import access_token_claims, temporary_expired
from .config import settings

ROLE_PERMISSIONS = {
    "SUPER_ADMIN": {"*"},
    "ADMIN": {"*"},
    "SALES_MANAGER": {"partners.view", "partners.manage", "pipeline.view", "pipeline.manage", "commercial.view", "commercial.manage", "reports.view"},
    "SALES_EXECUTIVE": {"partners.view", "pipeline.view", "pipeline.manage", "commercial.view"},
    "DESIGNER": {"pipeline.view", "design.manage", "boq.manage"},
    "ENGINEER": {"pipeline.view", "design.manage", "boq.manage"},
    "ACCOUNTS": {"commercial.view", "payments.manage", "reports.view"},
    "WAREHOUSE": {"inventory.view", "inventory.receive", "inventory.transfer", "dispatch.manage"},
    "DISPATCH": {"inventory.view", "dispatch.manage"},
    "SERVICE": {"rma.view", "rma.manage", "tickets.manage"},
    "RMA": {"rma.view", "rma.manage", "tickets.manage"},
    "PARTNER_ADMIN": {"partner.self", "pipeline.view", "commercial.view", "inventory.view", "rma.view", "rma.create"},
    "PARTNER_USER": {"partner.self", "commercial.view", "rma.view", "rma.create"},
    "USER": set(),
}

def get_current_user(request: Request, access_token: str | None = Cookie(default=None), db: Session = Depends(get_db)) -> User:
    if settings.clerk_auth_enabled:
        from .clerk_auth import authenticate_clerk_user, has_clerk_session
    if settings.clerk_auth_enabled and has_clerk_session(request):
        user = authenticate_clerk_user(request, db)
        return _authorize_request_user(request, db, user)
    if settings.clerk_auth_enabled and not settings.clerk_legacy_auth_enabled:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Sign in with Clerk")
    user, _ = validate_session_token(access_token, db)
    return _authorize_request_user(request, db, user)


def validate_session_token(token: str | None, db: Session, *, token_type: str = "access", require_session: bool = False) -> tuple[User, str | None]:
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")
    try:
        claims = access_token_claims(token, token_type=token_type)
        user_id = str(claims["sub"])
    except jwt.PyJWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session expired")
    user = db.get(User, user_id)
    if not user or user.status != "ACTIVE":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User unavailable")
    if claims.get("ver", 0) != user.auth_version or temporary_expired(user):
        raise HTTPException(401, "Session expired; sign in again")
    session_id = claims.get("sid")
    if require_session and not session_id:
        raise HTTPException(401, "Refresh the B2B session")
    if session_id:
        session = db.get(AuthSession, session_id)
        if (
            session is None
            or session.user_id != user.id
            or session.expires_at.replace(tzinfo=timezone.utc) <= datetime.now(timezone.utc)
        ):
            raise HTTPException(401, "Session expired; sign in again")
    return user, session_id


def _authorize_request_user(request: Request, db: Session, user: User) -> User:
    if user.must_change_password and request.url.path not in {
        "/api/v1/auth/me", "/api/v1/auth/change-password",
        "/api/v1/auth/clerk-password-confirmed", "/api/v1/auth/logout",
    }:
        raise HTTPException(403, "Password change is required before accessing projects")
    # Session/account operations precede application routing and must work even
    # when a user follows a link to an application they cannot access.
    user._active_workspace = None if request.url.path.startswith("/api/v1/auth/") else (
        request.headers.get("X-Application") or request.query_params.get("workspace"))
    if user._active_workspace:
        user._active_workspace = user._active_workspace.upper()
        ensure_workspace(user, user._active_workspace)
    from . import models as m
    from .api import ensure_project_access, ensure_building_access, ensure_record_access
    from sqlalchemy import select
    import re
    # Resolve existing route IDs to real records. Individual route permission checks still apply.
    resources = {"products": m.Product, "product-variants": m.Product, "product-families": m.ProductFamily,
        "product-media": m.ProductMedia, "projects": m.Project, "buildings": m.Building, "floors": m.Floor,
        "rooms": m.Room, "inquiries": m.Inquiry, "quotations": m.Quotation, "orders": m.Order,
        "invoices": m.Invoice, "project-documents": m.ProjectDocument, "product-proposals": m.ProductProposal,
        "financial-documents": m.FinancialDocument, "rmas": m.RMARequest, "dispatches": m.Dispatch,
        "tickets": m.SupportTicket, "customer-invitations": m.CustomerInvitation, "approval-requests": m.ApprovalRequest}
    for kind, identifier in re.findall(r"/(" + "|".join(resources) + r")/([^/?]+)", request.url.path):
        row = db.get(resources[kind], identifier)
        if not row: continue
        if kind in {"quotations", "orders", "invoices", "inquiries"}: ensure_record_access(db, user, row)
        elif kind == "projects": ensure_project_access(db, user, row.id)
        elif kind in {"buildings", "floors", "rooms"}:
            building = row if kind == "buildings" else row.building if kind == "floors" else row.floor.building
            ensure_building_access(db, user, building.project_id, building.id)
        elif kind in {"products", "product-variants", "product-families"}: ensure_workspace(user, row.workspace)
        elif kind == "product-media":
            if row.product or row.family: ensure_workspace(user, (row.product or row.family).workspace)
        elif kind in {"project-documents", "product-proposals"}:
            ensure_project_access(db, user, row.project_id)
            if row.building_id: ensure_building_access(db, user, row.project_id, row.building_id)
            if kind == "product-proposals": ensure_workspace(user, row.product.workspace)
        elif kind in {"financial-documents", "rmas", "dispatches", "tickets", "customer-invitations", "approval-requests"}:
            from .operations_api import project_access
            project_id = row.order.project_id if kind == "dispatches" else row.project_id
            project_access(db, user, project_id)
            if not project_id and user.role != "SUPER_ADMIN":
                creator = getattr(row, "created_by", None) or getattr(row, "requested_by", None)
                if creator != user.id:
                    raise HTTPException(403, "Operation belongs to another account")
            if kind == "financial-documents":
                from .api import require_project_permission
                require_project_permission(db, user, project_id, "commercial.documents.view")
                require_project_permission(db, user, project_id, "commercial.prices.view")
    return user


def require_csrf(request: Request, x_csrf_token: str | None = Header(default=None)):
    if settings.clerk_auth_enabled and request.headers.get("Authorization", "").lower().startswith("bearer "):
        return
    cookie = request.cookies.get("csrf_token")
    if not cookie or not x_csrf_token or cookie != x_csrf_token:
        raise HTTPException(status_code=403, detail="CSRF validation failed")


def has_permission(user: User, permission: str) -> bool:
    grants = set(user.permissions or []) | ROLE_PERMISSIONS.get(user.role.upper(), set())
    return "*" in grants or permission in grants


def require_permission(permission: str):
    def dependency(user: User = Depends(get_current_user)) -> User:
        if not has_permission(user, permission):
            raise HTTPException(status_code=403, detail="Permission denied")
        return user
    return dependency


def ensure_workspace(user: User, workspace: str):
    workspace = workspace.upper()
    active = getattr(user, "_active_workspace", None)
    if active and active != workspace:
        raise HTTPException(403, "Resource does not belong to the active application")
    if workspace not in {"LIGHTING", "AUTOMATION"}:
        raise HTTPException(status_code=422, detail="Application must be LIGHTING or AUTOMATION")
    # SUPER_ADMIN is global. Every other account, including ADMIN, is constrained
    # to its explicitly granted applications. This prevents an admin assigned only
    # LIGHTING from reaching AUTOMATION APIs by calling them directly.
    if user.role != "SUPER_ADMIN" and workspace not in [str(x).upper() for x in (user.workspaces or [])]:
        raise HTTPException(status_code=403, detail="Workspace not permitted")
