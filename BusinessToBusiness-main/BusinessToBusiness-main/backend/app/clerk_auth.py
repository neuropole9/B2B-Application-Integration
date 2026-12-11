from __future__ import annotations

from datetime import datetime, timezone
from functools import lru_cache
import logging

from fastapi import HTTPException, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from clerk_backend_api import Clerk
from clerk_backend_api.models import EmailAddressIdentificationStatus
from clerk_backend_api.security.types import AuthenticateRequestOptions

from .config import settings
from . import models as m


logger = logging.getLogger(__name__)


@lru_cache
def clerk_client() -> Clerk:
    if not settings.clerk_secret_key:
        raise RuntimeError("CLERK_SECRET_KEY is required when Clerk authentication is enabled")
    return Clerk(bearer_auth=settings.clerk_secret_key)


def has_clerk_session(request: Request) -> bool:
    authorization = request.headers.get("Authorization", "")
    return authorization.lower().startswith("bearer ") or bool(request.cookies.get("__session"))


def create_clerk_user(user: m.User, temporary_password: str) -> str | None:
    """Provision a Clerk identity while keeping authorization in the local database."""
    if not settings.clerk_auth_enabled:
        return None
    parts = user.name.strip().split(maxsplit=1)
    remote = clerk_client().users.create(
        external_id=user.id,
        first_name=parts[0] if parts else user.name,
        last_name=parts[1] if len(parts) > 1 else None,
        email_address=[user.email],
        email_address_identification_status=[EmailAddressIdentificationStatus.RESERVED],
        password=temporary_password,
        public_metadata={"local_role": user.role},
    )
    return str(remote.id)


def delete_clerk_user(clerk_user_id: str | None) -> None:
    """Remove a managed external identity before its local account is deleted."""
    if not settings.clerk_auth_enabled or not clerk_user_id:
        return
    try:
        clerk_client().users.delete(user_id=clerk_user_id)
    except Exception as exc:
        # A previously removed Clerk identity is already in the desired state.
        if getattr(exc, "status_code", None) == 404:
            return
        raise


def provision_clerk_user(user: m.User, password: str) -> str | None:
    """Create or link the Clerk identity completed through a local invitation.

    The local database remains the authorization source.  This function only
    ensures that the same email/password can authenticate through Clerk.
    """
    if not settings.clerk_auth_enabled:
        return None
    client = clerk_client()
    if user.clerk_user_id:
        client.users.update(
            user_id=user.clerk_user_id,
            external_id=user.id,
            password=password,
        )
        return user.clerk_user_id

    matches = list(client.users.list(request={"email_address": [user.email]}))
    if len(matches) > 1:
        raise RuntimeError("Multiple Clerk identities use this email address")
    if matches:
        remote = matches[0]
        external_id = getattr(remote, "external_id", None)
        if external_id and external_id != user.id:
            raise RuntimeError("The Clerk identity belongs to a different local account")
        remote = client.users.update(
            user_id=str(remote.id),
            external_id=user.id,
            password=password,
        )
        return str(remote.id)
    return create_clerk_user(user, password)


def _remote_identity(clerk_user_id: str) -> tuple[str | None, str | None, str | None]:
    remote = clerk_client().users.get(user_id=clerk_user_id)
    external_id = getattr(remote, "external_id", None)
    first_name = getattr(remote, "first_name", None) or ""
    last_name = getattr(remote, "last_name", None) or ""
    name = " ".join(part for part in (first_name, last_name) if part).strip() or None
    email = None
    primary_id = getattr(remote, "primary_email_address_id", None)
    addresses = getattr(remote, "email_addresses", None) or []
    primary = next((item for item in addresses if getattr(item, "id", None) == primary_id), None)
    selected = primary or (addresses[0] if addresses else None)
    if selected:
        email = getattr(selected, "email_address", None)
    return external_id, email, name


def _resolve_local_user(db: Session, clerk_user_id: str) -> m.User:
    user = db.scalar(select(m.User).where(m.User.clerk_user_id == clerk_user_id))
    if user:
        return user

    external_id, email, name = _remote_identity(clerk_user_id)
    if external_id:
        user = db.get(m.User, external_id)
    if not user and email:
        user = db.scalar(select(m.User).where(func.lower(func.trim(m.User.email)) == email.strip().lower()))
    if not user:
        if not email:
            raise HTTPException(403, "Your Clerk account has no email address and cannot be provisioned")
        user = m.User(
            name=name or email.split("@", 1)[0],
            email=email.strip().lower(),
            clerk_user_id=clerk_user_id,
            password_hash="CLERK_MANAGED",
            role="USER",
            status="ACTIVE",
            workspaces=[],
            permissions=[],
            must_change_password=False,
        )
        db.add(user)
    elif user.clerk_user_id and user.clerk_user_id != clerk_user_id:
        raise HTTPException(409, "This local account is linked to a different Clerk user")
    else:
        user.clerk_user_id = clerk_user_id
        if name and not user.name:
            user.name = name
        if user.status == "PENDING":
            user.status = "ACTIVE"
    user.last_login = datetime.now(timezone.utc)
    db.commit()
    db.refresh(user)
    return user


def authenticate_clerk_user(request: Request, db: Session) -> m.User:
    options = AuthenticateRequestOptions(
        authorized_parties=settings.clerk_parties or None,
        jwt_key=settings.clerk_jwt_key,
        accepts_token=["session_token"],
    )
    state = clerk_client().authenticate_request(request, options)
    if not state.is_signed_in:
        reason = getattr(state, "reason", None)
        logger.warning("Clerk session rejected: %s", reason or "unknown reason")
        raise HTTPException(401, str(reason or "Invalid Clerk session"))
    payload = state.payload or {}
    clerk_user_id = payload.get("sub")
    if not clerk_user_id:
        raise HTTPException(401, "Clerk session is missing a user identifier")
    user = _resolve_local_user(db, str(clerk_user_id))
    if user.status != "ACTIVE":
        raise HTTPException(401, "User unavailable")
    return user
