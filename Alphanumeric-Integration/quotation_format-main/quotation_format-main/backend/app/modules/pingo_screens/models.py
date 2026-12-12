from datetime import date, datetime, timezone
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    JSON,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class PingoOrganization(Base):
    __tablename__ = "pingo_screens_organizations"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    owner_clerk_id: Mapped[str] = mapped_column(String(255), unique=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    legal_name: Mapped[str] = mapped_column(String(240), nullable=False)
    settings: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now
    )

    customers: Mapped[list["PingoCustomer"]] = relationship(
        back_populates="organization", cascade="all, delete-orphan"
    )
    quotations: Mapped[list["PingoQuotation"]] = relationship(
        back_populates="organization", cascade="all, delete-orphan"
    )


class PingoCustomer(Base):
    __tablename__ = "pingo_screens_customers"
    __table_args__ = (
        UniqueConstraint("organization_id", "id", name="uq_pingo_customer_org_id"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    organization_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("pingo_screens_organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    company_name: Mapped[str] = mapped_column(Text, nullable=False)
    contact_person: Mapped[str] = mapped_column(Text, nullable=False, default="")
    address: Mapped[str] = mapped_column(Text, nullable=False, default="")
    email: Mapped[str] = mapped_column(Text, nullable=False, default="")
    phone: Mapped[str] = mapped_column(Text, nullable=False, default="")
    gstin: Mapped[str | None] = mapped_column(Text, nullable=True)
    archived: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now
    )

    organization: Mapped[PingoOrganization] = relationship(back_populates="customers")


class PingoQuotation(Base):
    __tablename__ = "pingo_screens_quotations"
    __table_args__ = (
        UniqueConstraint(
            "organization_id",
            "quote_number",
            "revision",
            name="uq_pingo_quote_number_revision",
        ),
        CheckConstraint("revision >= 0", name="ck_pingo_quote_revision_nonnegative"),
        CheckConstraint("JSON_LENGTH(`rows`) <= 10", name="ck_pingo_quote_rows_limit"),
        CheckConstraint("JSON_LENGTH(`columns`) <= 8", name="ck_pingo_quote_columns_limit"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    organization_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("pingo_screens_organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    customer_id: Mapped[str | None] = mapped_column(
        String(64),
        ForeignKey("pingo_screens_customers.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="draft")
    quote_number: Mapped[str] = mapped_column(String(100), nullable=False)
    revision: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    parent_quote_id: Mapped[str | None] = mapped_column(
        String(64),
        ForeignKey("pingo_screens_quotations.id", ondelete="SET NULL"),
        nullable=True,
    )
    quote_date: Mapped[date] = mapped_column(Date, nullable=False)
    quote_metadata: Mapped[dict] = mapped_column("metadata", JSON, nullable=False, default=dict)
    equipment: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    columns: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    rows: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    financial_config: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    sections: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    technical_specs: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    product_images: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    document: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    customer_snapshot: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    company_snapshot: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    issued_totals: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_by: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now
    )
    issued_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    organization: Mapped[PingoOrganization] = relationship(back_populates="quotations")
    issued_document: Mapped["PingoIssuedDocument | None"] = relationship(
        back_populates="quotation", cascade="all, delete-orphan", uselist=False
    )


class PingoIssuedDocument(Base):
    __tablename__ = "pingo_screens_issued_documents"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    quotation_id: Mapped[str] = mapped_column(
        ForeignKey("pingo_screens_quotations.id", ondelete="RESTRICT"),
        nullable=False,
        unique=True,
    )
    organization_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("pingo_screens_organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    storage_path: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    pdf_bytes: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    quotation: Mapped[PingoQuotation] = relationship(back_populates="issued_document")


class PingoAuditEvent(Base):
    __tablename__ = "pingo_screens_audit_events"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    organization_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("pingo_screens_organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    actor_id: Mapped[str] = mapped_column(String(255), nullable=False)
    event_type: Mapped[str] = mapped_column(String(100), nullable=False)
    target_table: Mapped[str] = mapped_column(String(100), nullable=False)
    target_id: Mapped[str] = mapped_column(String(64), nullable=False)
    details: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
