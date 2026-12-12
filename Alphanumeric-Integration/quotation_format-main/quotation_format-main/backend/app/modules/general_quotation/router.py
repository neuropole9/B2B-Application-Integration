
from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.security import CurrentUser
from app.db.session import get_db
from app.modules.users.models import User

from .models import GeneralSavedQuotation
from .schemas import QuotationData


router = APIRouter(
    prefix="/api/general/quotations",
    tags=["General Quotations"],
)


QuotationStatus = Literal["DRAFT", "SAVED"]


class SaveQuotationRequest(BaseModel):
    status: QuotationStatus = "DRAFT"
    data: QuotationData


class QuotationSummaryResponse(BaseModel):
    id: int
    status: QuotationStatus

    quoteNumber: str
    customerName: str
    customerCompany: str
    projectName: str
    quoteDate: str

    ownerUserId: str | None = None
    createdByName: str | None = None
    createdByEmail: str | None = None

    createdAt: datetime
    updatedAt: datetime


class SavedQuotationResponse(QuotationSummaryResponse):
    data: QuotationData


class QuotationListResponse(BaseModel):
    items: list[QuotationSummaryResponse] = Field(
        default_factory=list
    )
    total: int = 0


class DeleteQuotationResponse(BaseModel):
    success: bool = True
    id: int


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def clean(value: object) -> str:
    return str(value or "").strip()


def current_app_user(
    clerk_user_id: CurrentUser,
    db: Session = Depends(get_db),
) -> User:
    user = db.scalar(
        select(User).where(
            User.clerk_user_id == clerk_user_id
        )
    )

    if user is None or not user.is_active:
        raise HTTPException(
            status_code=403,
            detail="Account not registered or disabled.",
        )

    return user


def is_admin(user: User) -> bool:
    return clean(user.role).lower() in {
        "admin",
        "super_admin",
    }


def validate_saved_quotation(data: QuotationData) -> None:
    errors = []

    if not clean(data.quote.quoteNumber):
        errors.append("Quotation number is required.")

    if not any(
        clean(item.description)
        for item in data.abstractItems
    ):
        errors.append(
            "At least one abstract item is required."
        )

    if not any(
        clean(product.description)
        for product in data.products
    ):
        errors.append(
            "At least one product is required."
        )

    if not any(
        column.visible
        for column in data.columns
    ):
        errors.append(
            "At least one product column must be visible."
        )

    if errors:
        raise HTTPException(
            status_code=422,
            detail=errors,
        )


def extract_search_fields(
    data: QuotationData,
) -> dict:
    return {
        "quote_number": clean(
            data.quote.quoteNumber
        ),
        "customer_name": clean(
            data.customer.name
        ),
        "customer_company": clean(
            data.customer.company
        ),
        "project_name": clean(
            data.quote.projectName
        ),
        "quote_date": clean(
            data.quote.quoteDate
        ),
        "notes": clean(
            data.notes
        ),
    }


def serialize_summary(
    record: GeneralSavedQuotation,
) -> QuotationSummaryResponse:
    return QuotationSummaryResponse(
        id=record.id,
        status=record.status,
        quoteNumber=clean(record.quote_number),
        customerName=clean(record.customer_name),
        customerCompany=clean(record.customer_company),
        projectName=clean(record.project_name),
        quoteDate=clean(record.quote_date),
        ownerUserId=record.owner_user_id,
        createdByName=record.created_by_name,
        createdByEmail=record.created_by_email,
        createdAt=record.created_at,
        updatedAt=record.updated_at,
    )


def serialize_detail(
    record: GeneralSavedQuotation,
) -> SavedQuotationResponse:
    try:
        quotation_data = QuotationData.model_validate(
            record.quotation_data
        )
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="Saved General Quotation data is invalid.",
        ) from exc

    return SavedQuotationResponse(
        **serialize_summary(record).model_dump(),
        data=quotation_data,
    )


def get_accessible_quotation(
    quotation_id: int,
    db: Session,
    user: User,
) -> GeneralSavedQuotation:
    record = db.get(
        GeneralSavedQuotation,
        quotation_id,
    )

    if record is None:
        raise HTTPException(
            status_code=404,
            detail="General Quotation not found.",
        )

    if (
        not is_admin(user)
        and record.owner_user_id != user.clerk_user_id
    ):
        raise HTTPException(
            status_code=404,
            detail="General Quotation not found.",
        )

    return record


@router.post(
    "",
    response_model=SavedQuotationResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_quotation(
    payload: SaveQuotationRequest,
    db: Session = Depends(get_db),
    user: User = Depends(current_app_user),
):
    if payload.status == "SAVED":
        validate_saved_quotation(payload.data)

    fields = extract_search_fields(payload.data)

    record = GeneralSavedQuotation(
        status=payload.status,
        owner_user_id=user.clerk_user_id,
        created_by_name=user.full_name,
        created_by_email=user.email,
        quotation_data=payload.data.model_dump(
            mode="json"
        ),
        **fields,
    )

    db.add(record)
    db.commit()
    db.refresh(record)

    return serialize_detail(record)


@router.get(
    "",
    response_model=QuotationListResponse,
)
def list_quotations(
    q: str | None = Query(
        default=None,
        max_length=255,
    ),
    quotation_status: QuotationStatus | None = Query(
        default=None,
        alias="status",
    ),
    limit: int = Query(
        default=100,
        ge=1,
        le=500,
    ),
    db: Session = Depends(get_db),
    user: User = Depends(current_app_user),
):
    statement = select(GeneralSavedQuotation)

    if not is_admin(user):
        statement = statement.where(
            GeneralSavedQuotation.owner_user_id
            == user.clerk_user_id
        )

    if quotation_status:
        statement = statement.where(
            GeneralSavedQuotation.status
            == quotation_status
        )

    search = clean(q)

    if search:
        pattern = f"%{search}%"

        statement = statement.where(
            or_(
                GeneralSavedQuotation.quote_number.ilike(
                    pattern
                ),
                GeneralSavedQuotation.customer_name.ilike(
                    pattern
                ),
                GeneralSavedQuotation.customer_company.ilike(
                    pattern
                ),
                GeneralSavedQuotation.project_name.ilike(
                    pattern
                ),
            )
        )

    statement = statement.order_by(
        GeneralSavedQuotation.updated_at.desc(),
        GeneralSavedQuotation.id.desc(),
    ).limit(limit)

    records = db.scalars(statement).all()

    return QuotationListResponse(
        items=[
            serialize_summary(record)
            for record in records
        ],
        total=len(records),
    )


@router.get(
    "/{quotation_id}",
    response_model=SavedQuotationResponse,
)
def get_quotation(
    quotation_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(current_app_user),
):
    record = get_accessible_quotation(
        quotation_id,
        db,
        user,
    )

    return serialize_detail(record)


@router.put(
    "/{quotation_id}",
    response_model=SavedQuotationResponse,
)
def update_quotation(
    quotation_id: int,
    payload: SaveQuotationRequest,
    db: Session = Depends(get_db),
    user: User = Depends(current_app_user),
):
    record = get_accessible_quotation(
        quotation_id,
        db,
        user,
    )

    if payload.status == "SAVED":
        validate_saved_quotation(payload.data)

    fields = extract_search_fields(payload.data)

    record.status = payload.status
    record.quotation_data = payload.data.model_dump(
        mode="json"
    )

    for field_name, value in fields.items():
        setattr(record, field_name, value)

    record.updated_at = utc_now()

    db.commit()
    db.refresh(record)

    return serialize_detail(record)


@router.delete(
    "/{quotation_id}",
    response_model=DeleteQuotationResponse,
)
def delete_quotation(
    quotation_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(current_app_user),
):
    record = get_accessible_quotation(
        quotation_id,
        db,
        user,
    )

    db.delete(record)
    db.commit()

    return DeleteQuotationResponse(
        success=True,
        id=quotation_id,
    )
