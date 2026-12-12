
from datetime import datetime, timezone
from typing import Optional
from uuid import uuid4

from sqlalchemy import (
    DateTime,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


def utc_now():
    return datetime.now(timezone.utc)


class LightingQuotation(Base):
    __tablename__ = "lighting_quotations"

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid4()),
    )

    quotation_number: Mapped[str] = mapped_column(
        String(120),
        unique=True,
        nullable=False,
        index=True,
    )

    quotation_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )

    customer: Mapped[dict] = mapped_column(
        JSON,
        nullable=False,
        default=dict,
    )

    # Every Lighting product is stored in this JSON array.
    products: Mapped[list] = mapped_column(
        JSON,
        nullable=False,
        default=list,
    )

    cover_image: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
    )

    closing_image: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
    )

    commercial: Mapped[dict] = mapped_column(
        JSON,
        nullable=False,
        default=dict,
    )

    terms_and_conditions: Mapped[list] = mapped_column(
        JSON,
        nullable=False,
        default=list,
    )

    bank_details: Mapped[dict] = mapped_column(
        JSON,
        nullable=False,
        default=dict,
    )

    signature_image: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
    )

    status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="Draft",
        index=True,
    )

    created_by: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True,
        index=True,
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
