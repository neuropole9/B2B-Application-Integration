
import logging
import os
from typing import Literal

from clerk_backend_api import Clerk
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, EmailStr, Field, SecretStr
from sqlalchemy import func, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.security import CurrentUser
from app.db.session import get_db
from app.modules.users.models import User


router = APIRouter(
    prefix="/api/users",
    tags=["Users"],
)

logger = logging.getLogger("uvicorn.error")

ADMIN_ROLES = ("admin", "super_admin")

UserRole = Literal[
    "admin",
    "project_manager",
    "employee",
    "store_manager",
]


# -------------------------------------------
# Request models
# -------------------------------------------

class CreateUserRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=255)
    email: EmailStr
    password: SecretStr = Field(min_length=12)
    role: UserRole = "employee"


class UpdateRoleRequest(BaseModel):
    role: UserRole


class UpdateStatusRequest(BaseModel):
    is_active: bool


# -------------------------------------------
# Admin authorization
# -------------------------------------------

def require_admin(
    clerk_user_id: CurrentUser,
    db: Session = Depends(get_db),
) -> User:
    admin = db.execute(
        select(User).where(
            User.clerk_user_id == clerk_user_id
        )
    ).scalar_one_or_none()

    if not admin or not admin.is_active:
        raise HTTPException(
            status_code=403,
            detail="Application access denied",
        )

    if admin.role not in ADMIN_ROLES:
        raise HTTPException(
            status_code=403,
            detail="Administrator permission required",
        )

    return admin


def serialize_user(user: User) -> dict:
    return {
        "id": user.id,
        "clerk_user_id": user.clerk_user_id,
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role,
        "is_active": user.is_active,
    }


def get_target_user(db: Session, user_id: int) -> User:
    user = db.execute(
        select(User)
        .where(User.id == user_id)
        .with_for_update()
    ).scalar_one_or_none()

    if user is None:
        raise HTTPException(
            status_code=404,
            detail="User not found",
        )

    return user


def lock_user_management(db: Session) -> None:
    # Serialize role/status changes so concurrent
    # requests cannot bypass administrator safeguards.
    db.execute(
        text("SELECT pg_advisory_xact_lock(91743002)")
    )


def prevent_self_change(admin: User, target: User) -> None:
    if admin.id == target.id:
        raise HTTPException(
            status_code=403,
            detail="You cannot change your own role or status",
        )


def ensure_admin_remains(db: Session) -> None:
    active_admins = db.execute(
        select(func.count(User.id)).where(
            User.role.in_(ADMIN_ROLES),
            User.is_active.is_(True),
        )
    ).scalar_one()

    if active_admins <= 1:
        raise HTTPException(
            status_code=409,
            detail="At least one active administrator is required",
        )


# -------------------------------------------
# List users
# -------------------------------------------

@router.get("")
def list_users(
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    users = db.execute(
        select(User).order_by(User.id.desc())
    ).scalars().all()

    return {
        "users": [serialize_user(user) for user in users],
        "total": len(users),
    }


# -------------------------------------------
# Create user
# -------------------------------------------

@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
)
def create_user(
    data: CreateUserRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    email = str(data.email).strip().lower()
    full_name = data.full_name.strip()

    if len(full_name) < 2:
        raise HTTPException(
            status_code=422,
            detail="Enter a valid full name",
        )

    existing = db.execute(
        select(User).where(
            func.lower(User.email) == email
        )
    ).scalar_one_or_none()

    if existing:
        raise HTTPException(
            status_code=409,
            detail="Email already registered in application",
        )

    secret_key = os.getenv("CLERK_SECRET_KEY")

    if not secret_key:
        raise HTTPException(
            status_code=500,
            detail="Clerk backend is not configured",
        )

    first_name, _, last_name = full_name.partition(" ")

    # Create identity in Clerk.
    try:
        with Clerk(bearer_auth=secret_key) as clerk:
            clerk_user = clerk.users.create(
                request={
                    "email_address": [email],
                    "first_name": first_name,
                    "last_name": last_name,
                    "password": data.password.get_secret_value(),
                }
            )

        if clerk_user is None or not clerk_user.id:
            raise RuntimeError(
                "Clerk did not return a user ID"
            )

        clerk_user_id = clerk_user.id

    except Exception:
        logger.exception("Clerk user creation failed")
        raise HTTPException(
            status_code=502,
            detail=(
                "Clerk could not create this account. "
                "Check the email, password, and Clerk settings."
            ),
        ) from None

    # Register the application user in PostgreSQL.
    user = User(
        clerk_user_id=clerk_user_id,
        email=email,
        full_name=full_name,
        role=data.role,
        is_active=True,
    )

    try:
        db.add(user)
        db.commit()
        db.refresh(user)

    except SQLAlchemyError:
        db.rollback()
        logger.exception("PostgreSQL user registration failed")

        try:
            with Clerk(bearer_auth=secret_key) as clerk:
                clerk.users.delete(user_id=clerk_user_id)
        except Exception:
            logger.exception(
                "Clerk cleanup failed for %s",
                clerk_user_id,
            )

        raise HTTPException(
            status_code=500,
            detail="Could not complete user registration",
        ) from None

    return {
        "message": "User created successfully",
        "user": serialize_user(user),
    }


# -------------------------------------------
# Update user role
# -------------------------------------------

@router.patch("/{user_id}/role")
def update_user_role(
    user_id: int,
    data: UpdateRoleRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    try:
        lock_user_management(db)
        user = get_target_user(db, user_id)

        prevent_self_change(admin, user)

        if user.role == "super_admin":
            raise HTTPException(
                status_code=403,
                detail="Super Admin role cannot be modified here",
            )

        if user.role == "admin" and data.role != "admin":
            ensure_admin_remains(db)

        user.role = data.role

        db.commit()
        db.refresh(user)

    except HTTPException:
        db.rollback()
        raise

    except SQLAlchemyError:
        db.rollback()
        logger.exception("Failed to update user role")
        raise HTTPException(
            status_code=500,
            detail="Could not update user role",
        ) from None

    return {
        "message": "User role updated successfully",
        "user": serialize_user(user),
    }


# -------------------------------------------
# Activate / Deactivate user
# -------------------------------------------

@router.patch("/{user_id}/status")
def update_user_status(
    user_id: int,
    data: UpdateStatusRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    try:
        lock_user_management(db)
        user = get_target_user(db, user_id)

        prevent_self_change(admin, user)

        if user.role == "super_admin":
            raise HTTPException(
                status_code=403,
                detail="Super Admin status cannot be changed here",
            )

        if (
            user.role in ADMIN_ROLES
            and user.is_active
            and not data.is_active
        ):
            ensure_admin_remains(db)

        user.is_active = data.is_active

        db.commit()
        db.refresh(user)

    except HTTPException:
        db.rollback()
        raise

    except SQLAlchemyError:
        db.rollback()
        logger.exception("Failed to update user status")
        raise HTTPException(
            status_code=500,
            detail="Could not update user status",
        ) from None

    return {
        "message": (
            "User activated successfully"
            if user.is_active
            else "User deactivated successfully"
        ),
        "user": serialize_user(user),
    }
