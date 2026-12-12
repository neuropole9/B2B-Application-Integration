import argparse
import os

from clerk_backend_api import Clerk
from sqlalchemy import create_engine, func, select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.core.config import get_clerk_settings
from app.db.session import SessionLocal
from app.modules.users.models import User


def link_existing_admin(email: str, source_host: str) -> None:
    email = email.strip().lower()
    if not email:
        raise ValueError("An account email is required")

    source_url = make_url(os.environ["DATABASE_URL"])
    if source_url.host not in {"localhost", "127.0.0.1"}:
        raise RuntimeError("The configured source database must be a loopback URL")
    if source_host != "host.docker.internal":
        raise RuntimeError("The source host must be host.docker.internal")
    source_engine = source_url.set(host=source_host)

    with Session(create_engine(source_engine, pool_pre_ping=True)) as source_db:
        source_user = source_db.scalar(
            select(User).where(func.lower(User.email) == email)
        )
        if source_user is None:
            raise RuntimeError("No matching account exists in the standalone Quotation database")
        user_data = {
            "id": source_user.id,
            "clerk_user_id": source_user.clerk_user_id,
            "email": source_user.email,
            "full_name": source_user.full_name,
            "role": source_user.role,
            "is_active": source_user.is_active,
            "created_at": source_user.created_at,
        }

    if not user_data["is_active"] or user_data["role"].lower() not in {
        "admin",
        "super_admin",
    }:
        raise RuntimeError("The standalone Quotation account is not an active administrator")

    secret_key, _, _ = get_clerk_settings()
    with Clerk(bearer_auth=secret_key) as clerk:
        clerk_users = list(
            clerk.users.list(request={"email_address": [email]})
        )

    matching_clerk_users = [
        clerk_user
        for clerk_user in clerk_users
        if any(
            address.email_address.strip().lower() == email
            for address in (getattr(clerk_user, "email_addresses", None) or [])
        )
    ]
    if len(matching_clerk_users) != 1:
        raise RuntimeError("Expected exactly one matching Clerk identity")

    clerk_user = matching_clerk_users[0]
    if str(clerk_user.id) != user_data["clerk_user_id"]:
        raise RuntimeError("The standalone account is linked to a different Clerk identity")
    if getattr(clerk_user, "banned", False) or getattr(clerk_user, "locked", False):
        raise RuntimeError("The linked Clerk identity is not active")

    with SessionLocal() as target_db:
        existing_by_clerk_id = target_db.scalar(
            select(User).where(User.clerk_user_id == user_data["clerk_user_id"])
        )
        existing_by_email = target_db.scalar(
            select(User).where(func.lower(User.email) == email)
        )
        existing_by_id = target_db.get(User, user_data["id"])
        existing = existing_by_clerk_id or existing_by_email or existing_by_id

        if existing:
            if (
                existing.id != user_data["id"]
                or existing.clerk_user_id != user_data["clerk_user_id"]
                or existing.email.strip().lower() != email
                or existing.role != user_data["role"]
                or not existing.is_active
            ):
                raise RuntimeError("A conflicting Quotation account already exists")
            return

        target_db.add(User(**user_data))
        target_db.commit()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Link an existing active Quotation administrator to the isolated database."
    )
    parser.add_argument("--source-host", default="host.docker.internal")
    args = parser.parse_args()
    email = os.getenv("QUOTATION_AUTH_LINK_EMAIL", "")
    link_existing_admin(email, args.source_host)
    print("Existing active Quotation administrator linked successfully.")


if __name__ == "__main__":
    main()
