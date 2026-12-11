"""Both legacy and secure image URLs share provider resolution and authorization."""
import logging
import mimetypes
from fastapi import HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import select, or_
from . import models as m
from .deps import ensure_workspace, has_permission
from .media_storage import get_media_provider, safe_component

log = logging.getLogger(__name__)


def catalogue_visible(db, user, workspace):
    ensure_workspace(user, workspace)
    if user.role in {"ADMIN", "SUPER_ADMIN", "SALES_MANAGER", "SALES_EXECUTIVE", "DESIGNER", "ENGINEER", "ACCOUNTS", "WAREHOUSE", "DISPATCH", "SERVICE", "RMA"} or has_permission(user, "catalogue.view") or has_permission(user, "products.view"):
        return True
    memberships = db.scalars(select(m.ProjectUser).where(m.ProjectUser.user_id == user.id,
        m.ProjectUser.status == "ACTIVE"))
    view_permissions = {"catalogue.view", "products.view"}
    return any(
        view_permissions.intersection(row.permissions or [])
        and workspace in (row.project.workspace_scope or [])
        and (row.workspace_scope is None or workspace in row.workspace_scope)
        for row in memberships
    )


def require_catalogue(db, user, workspace):
    if not catalogue_visible(db, user, workspace): raise HTTPException(403, "Catalogue browsing permission is required")


def project_product_visible(db, user, product_ids, workspace):
    ensure_workspace(user, workspace)
    memberships = db.scalars(select(m.ProjectUser).where(m.ProjectUser.user_id == user.id, m.ProjectUser.status == "ACTIVE")).all()
    allowed_projects = [x.project_id for x in memberships if workspace in (x.project.workspace_scope or []) and (x.workspace_scope is None or workspace in x.workspace_scope)]
    project_use = db.scalar(select(m.RoomProduct.id).join(m.ProjectUser, m.ProjectUser.project_id == m.RoomProduct.project_id).where(
        m.RoomProduct.project_id.in_(allowed_projects), m.RoomProduct.product_id.in_(product_ids), m.ProjectUser.user_id == user.id, m.ProjectUser.status == "ACTIVE",
        or_(m.ProjectUser.building_id.is_(None), m.ProjectUser.building_id == m.RoomProduct.building_id)).limit(1))
    inquiry_use = db.scalar(select(m.RoomRequirement.id).join(m.Inquiry).join(m.Room).join(m.Floor).join(m.ProjectUser, m.ProjectUser.project_id == m.Inquiry.project_id).where(
        m.Inquiry.project_id.in_(allowed_projects), m.RoomRequirement.product_id.in_(product_ids), m.ProjectUser.user_id == user.id, m.ProjectUser.status == "ACTIVE",
        or_(m.ProjectUser.building_id.is_(None), m.ProjectUser.building_id == m.Floor.building_id)).limit(1))
    return bool(project_use or inquiry_use)


def media_response(media_id, db, user):
    row = db.get(m.ProductMedia, media_id)
    if not row or row.archived_at or row.upload_status != "READY":
        log.info("media_unavailable id=%s reason=record_or_upload_state", media_id)
        raise HTTPException(404, "Image unavailable")
    parent = row.product or row.product_model or row.family
    if not parent:
        log.info("media_unavailable id=%s reason=orphan", media_id)
        raise HTTPException(404, "Image unavailable")
    workspace = parent.workspace
    ensure_workspace(user, workspace)
    allowed = catalogue_visible(db, user, workspace) and (parent.status == "ACTIVE" or user.role in {"ADMIN","SUPER_ADMIN"})
    if not allowed:
        product_ids = select(m.Product.id).where(m.Product.workspace == workspace,
            m.Product.id == row.product_id if row.product_id else m.Product.product_model_id == row.product_model_id if row.product_model_id else m.Product.family_id == row.product_family_id)
        if not project_product_visible(db, user, product_ids, workspace): raise HTTPException(403, "Media access denied")
    try:
        visited=set()
        while row.source_media_id:
            if row.id in visited: raise FileNotFoundError('Cyclic media reference')
            visited.add(row.id)
            original=db.get(m.ProductMedia,row.source_media_id)
            if not original or original.workspace!=workspace: raise FileNotFoundError('Missing shared media')
            row=original
        stream = get_media_provider(row.storage_provider).open(row.provider_file_id or row.storage_key, row.storage_key)
    except FileNotFoundError:
        log.warning("media_unavailable id=%s provider=%s reason=missing_bytes", media_id, row.storage_provider)
        raise HTTPException(404, "Stored image is missing")
    except Exception as exc:
        status = getattr(getattr(exc, "resp", None), "status", None)
        reason = "missing_bytes" if status == 404 else "provider_unavailable"
        log.warning("media_unavailable id=%s provider=%s reason=%s", media_id, row.storage_provider, reason)
        raise HTTPException(404 if status == 404 else 503, "Image unavailable" if status == 404 else "Image storage temporarily unavailable")
    # BytesIO providers expose an exact length; do not trust stale database size metadata.
    stream.seek(0, 2); length = stream.tell(); stream.seek(0)
    mime = row.mime_type or (row.media_type if "/" in (row.media_type or "") else None) or mimetypes.guess_type(row.original_filename or row.stored_filename or row.storage_key)[0] or "application/octet-stream"
    return StreamingResponse(stream, media_type=mime, headers={
        "Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff",
        "Content-Disposition": f'inline; filename="{safe_component(row.original_filename or row.stored_filename or "product-image")}"',
        "Content-Length": str(length),
    })
