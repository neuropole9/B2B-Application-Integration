
from __future__ import annotations

import logging

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    UploadFile,
)
from fastapi.concurrency import run_in_threadpool

from .router import current_app_user

from .pdf_import_service import (
    extract_products_from_pdf,
)

from .full_quotation_import_service import (
    extract_full_quotation_from_pdf,
)


logger = logging.getLogger(__name__)

MAX_PDF_SIZE = 15 * 1024 * 1024


router = APIRouter(
    prefix="/api/general/quotation",
    tags=["General Quotation PDF Import"],
    dependencies=[Depends(current_app_user)],
)


async def read_uploaded_pdf(
    file: UploadFile,
) -> bytes:
    """
    Validate the uploaded PDF and enforce
    a maximum file size of 15 MB.
    """

    filename = file.filename or ""

    if not filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=400,
            detail="Please upload a PDF file.",
        )

    try:
        pdf_bytes = await file.read(
            MAX_PDF_SIZE + 1
        )
    finally:
        await file.close()

    if not pdf_bytes:
        raise HTTPException(
            status_code=400,
            detail="The uploaded PDF is empty.",
        )

    if len(pdf_bytes) > MAX_PDF_SIZE:
        raise HTTPException(
            status_code=413,
            detail="PDF must be smaller than 15 MB.",
        )

    if not pdf_bytes.startswith(b"%PDF-"):
        raise HTTPException(
            status_code=400,
            detail="The uploaded file is not a valid PDF.",
        )

    return pdf_bytes


@router.post("/import-pdf")
async def import_product_boq_pdf(
    file: UploadFile = File(...),
):
    """
    Import products from a PDF into
    an individual quotation Part.

    The frontend determines whether the
    imported products belong to Part A,
    Part B, or Part C.
    """

    pdf_bytes = await read_uploaded_pdf(file)

    try:
        result = await run_in_threadpool(
            extract_products_from_pdf,
            pdf_bytes,
        )

        return result

    except Exception as exc:
        logger.exception(
            "General Quotation product PDF import failed"
        )

        raise HTTPException(
            status_code=422,
            detail=(
                "Unable to extract products "
                "from the uploaded PDF."
            ),
        ) from exc


@router.post("/import-full-pdf")
async def import_complete_quotation_pdf(
    file: UploadFile = File(...),
):
    """
    Import a complete General Quotation PDF.

    Extracts available quotation details,
    abstract items, products, terms,
    and other supported information.
    """

    pdf_bytes = await read_uploaded_pdf(file)

    try:
        result = await run_in_threadpool(
            extract_full_quotation_from_pdf,
            pdf_bytes,
        )

        return result

    except Exception as exc:
        logger.exception(
            "General Quotation full PDF import failed"
        )

        raise HTTPException(
            status_code=422,
            detail=(
                "Unable to extract the complete "
                "quotation from the uploaded PDF."
            ),
        ) from exc
