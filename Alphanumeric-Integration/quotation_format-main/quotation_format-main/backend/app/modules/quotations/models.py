
from sqlalchemy import (
    Column,
    String,
    DateTime,
    JSON,
    Integer,
    ForeignKey,
)
from app.db.base import Base


class Inquiry(Base):
    __tablename__ = "inquiries"

    id = Column(String, primary_key=True)

    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
    )

    updated_at = Column(
        DateTime(timezone=True),
        nullable=False,
    )

    status = Column(
        String,
        nullable=False,
        default="Draft",
    )

    customer = Column(JSON, nullable=False)
    floors = Column(JSON, nullable=False)
    items = Column(JSON, nullable=False)
    terms = Column(JSON, nullable=False)

    # Existing Clerk-based ownership.
    created_by = Column(
        String,
        nullable=True,
        index=True,
    )

    # Optional link to a Project.
    # Existing quotations remain unlinked.
    project_id = Column(
        Integer,
        ForeignKey("projects.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
