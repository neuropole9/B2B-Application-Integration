
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import (
    DateTime,
    Index,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class GeneralSavedQuotation(Base):
    __tablename__ = "general_saved_quotations"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="DRAFT",
        index=True,
    )

    quote_number: Mapped[str | None] = mapped_column(
        String(150),
        nullable=True,
        index=True,
    )

    customer_name: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
        index=True,
    )

    customer_company: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    project_name: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
        index=True,
    )

    quote_date: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
    )

    # Clerk user ID of the quotation creator.
    owner_user_id: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
        index=True,
    )

    created_by_name: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    created_by_email: Mapped[str | None] = mapped_column(
        String(320),
        nullable=True,
    )

    # Complete General Quotation data:
    # First page, abstract, products, terms,
    # bank details, signature and other settings.
    quotation_data: Mapped[dict[str, Any]] = mapped_column(
        JSON,
        nullable=False,
        default=dict,
    )

    notes: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
    )

    __table_args__ = (
        Index(
            "ix_general_saved_quotations_owner_updated",
            "owner_user_id",
            "updated_at",
        ),
    )
