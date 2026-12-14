import json
import os
from typing import Annotated
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request as UpstreamRequest, build_opener
from uuid import UUID

from fastapi import Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.modules.users.models import User


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def load_identity_links() -> dict[str, int]:
    links = json.loads(os.getenv("QUOTATION_IDENTITY_LINKS") or "{}")
    if not isinstance(links, dict) or any(
        str(UUID(identity)) != identity or type(local_id) is not int or local_id < 1
        for identity, local_id in links.items()
    ) or len(set(links.values())) != len(links):
        raise ValueError("Expected one-to-one B2B UUID to Quotation user ID links")
    return links


identity_links = load_identity_links()
session_url = os.getenv("B2B_SESSION_URL")
opener = build_opener(NoRedirect())
provisioned_roles = {"ADMIN": "admin", "SUPER_ADMIN": "super_admin"}


def resolve_linked_user(url: str | None, headers: dict[str, str], db: Session) -> User:
    if not url:
        raise HTTPException(503, "B2B authentication service is not configured")

    try:
        upstream = UpstreamRequest(url, headers=headers)
        with opener.open(upstream, timeout=5) as response:
            profile = json.load(response)
            identity = str(UUID(profile["id"]))
            email = profile["email"]
            name = profile["name"]
            role = profile["role"]
            if not all(isinstance(value, str) and 0 < len(value) <= 255 for value in (email, name, role)):
                raise ValueError("Invalid B2B profile")
    except HTTPError as error:
        if error.code in (401, 403):
            raise HTTPException(error.code, "B2B session or access denied") from None
        raise HTTPException(503, "B2B authentication service unavailable") from None
    except (URLError, TimeoutError, ValueError, KeyError, TypeError, AttributeError):
        raise HTTPException(503, "B2B authentication service unavailable") from None

    local_id = identity_links.get(identity)
    if local_id is None:
        local_role = provisioned_roles.get(role)
        if local_role is None:
            raise HTTPException(403, "B2B role does not allow Quotation provisioning")
        return resolve_provisioned_user(db, identity, email, name, local_role)

    user = db.get(User, local_id)
    if user is None or not user.is_active:
        raise HTTPException(403, "No verified active Quotation account is linked to your B2B account")
    return user


def resolve_provisioned_user(db: Session, identity: str, email: str, name: str, role: str) -> User:
    # Reuse the unique ownership key column without linking by email or changing legacy rows.
    ownership_key = f"b2b:{identity}"
    lookup = select(User).where(User.clerk_user_id == ownership_key)
    user = db.scalar(lookup)
    if user is None:
        user = User(clerk_user_id=ownership_key, email=email, full_name=name, role=role)
        db.add(user)
        try:
            db.commit()
        except IntegrityError:
            # A concurrent first request can create the same identity. Start a new
            # transaction so MySQL can see the committed winner.
            db.rollback()
            user = db.scalar(lookup)
            if user is None:
                raise

    if not user.is_active:
        raise HTTPException(403, "Quotation account disabled")
    if user.role != role:
        user.role = role
        db.commit()
    return user


def require_authenticated_user(request: Request, db: Session = Depends(get_db)) -> str:
    scheme, _, token = request.headers.get("authorization", "").partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise HTTPException(401, "B2B authentication required")
    user = resolve_linked_user(session_url, {"Authorization": f"Bearer {token}"}, db)

    # Existing ownership keys also identify invoices, purchase orders and signatures.
    return user.clerk_user_id


def require_pingo_page_user(request: Request, db: Session = Depends(get_db)) -> None:
    token = request.cookies.get("access_token")
    if not token:
        raise HTTPException(401, "B2B authentication required")
    resolve_linked_user(os.getenv("B2B_PAGE_SESSION_URL"), {"Cookie": f"access_token={token}"}, db)


CurrentUser = Annotated[str, Depends(require_authenticated_user)]
