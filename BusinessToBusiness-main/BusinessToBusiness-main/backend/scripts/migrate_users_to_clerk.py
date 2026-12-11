"""Import local users into Clerk while retaining local authorization records."""
from __future__ import annotations

import argparse
import sys

from sqlalchemy import select

from app.clerk_auth import clerk_client
from app.config import settings
from app.db import SessionLocal
from app.models import User


def split_name(value: str) -> tuple[str, str | None]:
    first, _, last = value.strip().partition(" ")
    return first or "User", last or None


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--limit", type=int, default=0)
    args = parser.parse_args()
    if not settings.clerk_secret_key:
        raise SystemExit("Set CLERK_SECRET_KEY before migrating users")

    with SessionLocal() as db:
        users = list(db.scalars(select(User).where(User.clerk_user_id.is_(None)).order_by(User.created_at)))
        if args.limit:
            users = users[:args.limit]
        if args.dry_run:
            print(f"Would migrate {len(users)} local users")
            return
        client = clerk_client()
        migrated = 0
        for user in users:
            first_name, last_name = split_name(user.name)
            kwargs = {
                "external_id": user.id,
                "first_name": first_name,
                "last_name": last_name,
                "email_address": [user.email.strip().lower()],
                "created_at": user.created_at.isoformat(),
            }
            if user.password_hash.startswith("$argon2id$"):
                kwargs.update(password_digest=user.password_hash, password_hasher="argon2id")
            try:
                remote = client.users.create(**kwargs)
            except Exception as exc:
                print(f"Failed {user.email}: {exc}", file=sys.stderr)
                continue
            user.clerk_user_id = remote.id
            user.must_change_password = False
            user.temporary_password_expires_at = None
            db.commit()
            migrated += 1
            print(f"Migrated {user.email}")
        print(f"Migrated {migrated} of {len(users)} users")


if __name__ == "__main__":
    main()
