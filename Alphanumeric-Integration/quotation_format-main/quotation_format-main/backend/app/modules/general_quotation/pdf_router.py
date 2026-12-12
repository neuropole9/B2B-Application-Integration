
from __future__ import annotations

import re

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import CurrentUser
from app.db.session import get_db
from app.modules.users.models import User

from .schemas import QuotationData
from .pdf_service import build_pdf


router = APIRouter(
    prefix="/api/general/quotation",
    tags=["General Quotation PDF"],
)


def require_active_user(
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


def safe_download_filename(filename: str) -> str:
    filename = re.sub(
        r"[^A-Za-z0-9._-]",
        "_",
        filename,
    ).strip("._")

    return filename or "quotation.pdf"


@router.post("/pdf")
def generate_general_quotation_pdf(
    payload: QuotationData,
    user: User = Depends(require_active_user),
):
    """
    Generate the original General Quotation PDF.

    The payload includes:
    - First page and client details
    - Abstract and Parts A/B/C
    - Products BOQ
    - GST settings
    - Terms and conditions
    - Signature and bank details
    """

    pdf_bytes, filename = build_pdf(payload)

    filename = safe_download_filename(filename)

    if not pdf_bytes:
        raise HTTPException(
            status_code=500,
            detail="PDF generation returned an empty file.",
        )

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": (
                f'attachment; filename="{filename}"'
            ),
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )
