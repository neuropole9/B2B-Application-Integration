
import hashlib
import io
import json
import os
import re
import uuid

from pathlib import Path

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    Request,
    Response,
    UploadFile,
)

from fastapi.responses import FileResponse
from PIL import Image, UnidentifiedImageError
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.modules.users.models import User as AppUser
from app.modules.quotations.routes import current_user

from .schemas import LightingQuotationPayload
from .pdf_service import create_lighting_pdf
from .service import (
    create_quotation,
    delete_quotation,
    get_authorized_quotation,
    list_quotations,
    prepare_quotation,
    serialize_quotation,
    update_quotation,
)


router = APIRouter(
    prefix="/api/lighting-quotations",
    tags=["Lighting Quotations"],
)

MAX_PDF_BODY_BYTES = 20 * 1024 * 1024
MAX_UPLOAD_BYTES = 3 * 1024 * 1024
MAX_IMAGE_PIXELS = 12_000_000

IMAGE_FIELDS = (
    "cover_image",
    "closing_image",
    "signature_image",
)

PRODUCT_IMAGE_FIELDS = (
    "image_1",
    "image_2",
)

# This must resolve to the same directory used by
# pdf_service.py.
IMAGE_ROOT = Path(
    os.getenv(
        "LIGHTING_IMAGE_STORAGE_DIR",
        str(
            Path(__file__).resolve().parents[3]
            / "private_lighting"
        ),
    )
).resolve()

PRODUCT_IMAGE_ROOT = IMAGE_ROOT / "products"

OWNER_PATTERN = re.compile(r"^[a-f0-9]{64}$")
FILENAME_PATTERN = re.compile(
    r"^[a-f0-9]{32}\.png$"
)


# ============================================================
# IMAGE STORAGE HELPERS
# ============================================================

def image_owner_key(user):
    """
    Avoid putting raw Clerk user IDs into file paths.
    """
    return hashlib.sha256(
        user.clerk_user_id.encode("utf-8")
    ).hexdigest()


def is_admin(user):
    return user.role in (
        "admin",
        "super_admin",
    )


def verify_image_content(binary):
    """
    Decode and validate the actual image bytes,
    not just the filename or Content-Type.

    Re-encoding strips embedded metadata and ensures
    the saved format matches its extension.
    """

    if not binary:
        raise HTTPException(
            status_code=422,
            detail="Image file is empty.",
        )

    if len(binary) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=413,
            detail="Image must be 3 MB or smaller.",
        )

    try:
        with Image.open(
            io.BytesIO(binary)
        ) as source:
            if source.format not in (
                "PNG",
                "JPEG",
                "WEBP",
            ):
                raise HTTPException(
                    status_code=422,
                    detail=(
                        "Only PNG, JPEG and WebP "
                        "images are supported."
                    ),
                )

            width, height = source.size

            if (
                width < 1
                or height < 1
                or width * height > MAX_IMAGE_PIXELS
            ):
                raise HTTPException(
                    status_code=422,
                    detail="Invalid image dimensions.",
                )

            source.load()

            if (
                "A" in source.getbands()
                or "transparency" in source.info
            ):
                image = source.convert("RGBA")
            else:
                image = source.convert("RGB")

            output = io.BytesIO()
            image.save(
                output,
                format="PNG",
                optimize=True,
            )

            result = output.getvalue()

    except HTTPException:
        raise

    except (
        UnidentifiedImageError,
        OSError,
        ValueError,
        Image.DecompressionBombError,
    ) as exc:
        raise HTTPException(
            status_code=422,
            detail="Invalid or damaged image file.",
        ) from exc

    if len(result) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=413,
            detail=(
                "Processed PNG exceeds 3 MB. "
                "Upload a smaller image."
            ),
        )

    return result


def resolve_product_image(owner, filename):
    if (
        not OWNER_PATTERN.fullmatch(owner)
        or not FILENAME_PATTERN.fullmatch(filename)
    ):
        raise HTTPException(
            status_code=404,
            detail="Image not found.",
        )

    path = (
        PRODUCT_IMAGE_ROOT
        / owner
        / filename
    ).resolve()

    try:
        path.relative_to(IMAGE_ROOT)
    except ValueError as exc:
        raise HTTPException(
            status_code=404,
            detail="Image not found.",
        ) from exc

    return path


# ============================================================
# IMAGE UPLOAD
# ============================================================

@router.post("/images", status_code=201)
async def upload_lighting_image(
    file: UploadFile = File(...),
    user: AppUser = Depends(current_user),
):
    """
    Upload a Lighting product image.

    Returns a permanent reference that can be saved
    in a product's image_1 or image_2 field.
    """

    if file.content_type not in (
        "image/png",
        "image/jpeg",
        "image/webp",
    ):
        raise HTTPException(
            status_code=422,
            detail=(
                "Only PNG, JPEG and WebP "
                "images are allowed."
            ),
        )

    try:
        binary = await file.read(
            MAX_UPLOAD_BYTES + 1
        )
    finally:
        await file.close()

    if len(binary) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=413,
            detail="Image must be 3 MB or smaller.",
        )

    processed = verify_image_content(binary)

    owner = image_owner_key(user)
    filename = f"{uuid.uuid4().hex}.png"

    directory = PRODUCT_IMAGE_ROOT / owner
    directory.mkdir(
        parents=True,
        exist_ok=True,
    )

    destination = resolve_product_image(
        owner,
        filename,
    )

    # Exclusive creation prevents accidental overwrites.
    try:
        with destination.open("xb") as output:
            output.write(processed)

    except FileExistsError as exc:
        raise HTTPException(
            status_code=409,
            detail="Image filename collision.",
        ) from exc

    except OSError as exc:
        raise HTTPException(
            status_code=500,
            detail="Unable to store the image.",
        ) from exc

    reference = (
        f"lighting/products/{owner}/{filename}"
    )

    return {
        "reference": reference,
        "filename": filename,
        "size": len(processed),
        "content_type": "image/png",
    }


# ============================================================
# AUTHENTICATED IMAGE RETRIEVAL
# ============================================================

@router.get("/images/{owner}/{filename}")
def get_lighting_image(
    owner: str,
    filename: str,
    user: AppUser = Depends(current_user),
):
    """
    Images are private.

    An employee can retrieve images uploaded under
    their own owner folder.

    Admins can retrieve images from all owner folders
    so they can view other employees' quotations.
    """

    if (
        not is_admin(user)
        and owner != image_owner_key(user)
    ):
        raise HTTPException(
            status_code=404,
            detail="Image not found.",
        )

    path = resolve_product_image(
        owner,
        filename,
    )

    if not path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Image not found.",
        )

    return FileResponse(
        path,
        media_type="image/png",
        headers={
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


# ============================================================
# PREPARE PDF DATA
# ============================================================

def prepare_pdf_data(raw):
    """
    Prepare quotation data for PDF generation.

    Preserve temporary images for PDF rendering,
    validate quotation fields, and recalculate
    commercial totals.
    """

    if not isinstance(raw, dict):
        raise HTTPException(
            status_code=422,
            detail="Expected quotation object",
        )

    allowed_fields = set(
        LightingQuotationPayload.model_fields.keys()
    )

    clean = {
        key: value
        for key, value in raw.items()
        if key in allowed_fields
    }

    images = {
        field: clean.get(field)
        for field in IMAGE_FIELDS
    }

    for field in IMAGE_FIELDS:
        clean[field] = None

    original_products = clean.get(
        "products",
        [],
    )

    if not isinstance(original_products, list):
        raise HTTPException(
            status_code=422,
            detail="Products must be an array",
        )

    clean_products = []
    product_images = []

    for product in original_products:
        if not isinstance(product, dict):
            raise HTTPException(
                status_code=422,
                detail="Invalid Lighting product",
            )

        product_images.append({
            field: product.get(field)
            for field in PRODUCT_IMAGE_FIELDS
        })

        cleaned_product = dict(product)

        for field in PRODUCT_IMAGE_FIELDS:
            cleaned_product[field] = None

        clean_products.append(cleaned_product)

    clean["products"] = clean_products

    try:
        payload = LightingQuotationPayload.model_validate(
            clean
        )

    except ValidationError as exc:
        raise HTTPException(
            status_code=422,
            detail=exc.errors(
                include_url=False,
                include_context=False,
            ),
        ) from exc

    pdf_validation_payload = payload.model_copy(
        update={"status": "Pending"}
    )

    data = prepare_quotation(
        pdf_validation_payload
    )

    data["status"] = payload.status

    for field, value in images.items():
        data[field] = value

    for product, original_images in zip(
        data["products"],
        product_images,
    ):
        product.update(original_images)

    return data


# ============================================================
# LIST LIGHTING QUOTATIONS
# ============================================================

@router.get("")
def get_lighting_quotations(
    db: Session = Depends(get_db),
    user: AppUser = Depends(current_user),
):
    return list_quotations(
        db,
        user,
    )


# ============================================================
# CREATE LIGHTING QUOTATION
# ============================================================


# ============================================================
# CREATE LIGHTING QUOTATION
# ============================================================

@router.post("", status_code=201)
def create_lighting_quotation(
    payload: LightingQuotationPayload,
    db: Session = Depends(get_db),
    user: AppUser = Depends(current_user),
):
    validate_quotation_image_ownership(
        payload.model_dump(mode="json"),
        user,
    )

    return create_quotation(
        db,
        payload,
        user,
    )

# ============================================================
# PDF PREVIEW AND DOWNLOAD
# ============================================================

@router.post("/preview.pdf")
async def lighting_pdf_preview(
    request: Request,
    user: AppUser = Depends(current_user),
):
    content_length = request.headers.get(
        "content-length"
    )

    if content_length is not None:
        try:
            size = int(content_length)

        except ValueError:
            raise HTTPException(
                status_code=400,
                detail="Invalid Content-Length",
            )

        if size > MAX_PDF_BODY_BYTES:
            raise HTTPException(
                status_code=413,
                detail="PDF request exceeds 20 MB",
            )

    body = bytearray()

    async for chunk in request.stream():
        body.extend(chunk)

        if len(body) > MAX_PDF_BODY_BYTES:
            raise HTTPException(
                status_code=413,
                detail="PDF request exceeds 20 MB",
            )

    try:
        raw = json.loads(body)

    except (ValueError, UnicodeDecodeError):
        raise HTTPException(
            status_code=422,
            detail="Invalid quotation JSON",
        )

    data = prepare_pdf_data(raw)

    # Reject cross-user image references, including
    # references supplied to an unsaved PDF preview.
    validate_quotation_image_ownership(
        data,
        user,
    )

    pdf_bytes = create_lighting_pdf(
        data
    )

    safe_number = re.sub(
        r"[^A-Za-z0-9_-]+",
        "_",
        data["quotation_number"],
    )[:100] or "Lighting_Quotation"

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition":
                f'inline; filename="{safe_number}.pdf"',
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


# ============================================================
# IMAGE OWNERSHIP CHECKS
# ============================================================

def validate_quotation_image_ownership(data, user):
    """
    Prevent ordinary employees from using another
    employee's private stored image reference.

    Admins may use any existing image reference.

    Legacy image references are not owner-scoped and
    remain accessible to administrators only.
    """

    references = []

    for field in IMAGE_FIELDS:
        reference = data.get(field)
        if reference:
            references.append(reference)

    for product in data.get("products") or []:
        for field in PRODUCT_IMAGE_FIELDS:
            reference = product.get(field)
            if reference:
                references.append(reference)

    own_prefix = (
        f"lighting/products/{image_owner_key(user)}/"
    )

    for reference in references:
        if not isinstance(reference, str):
            raise HTTPException(
                status_code=422,
                detail="Invalid image reference.",
            )

        # Base64 images are permitted by the existing
        # preview route but are never persisted.
        if reference.startswith("data:"):
            continue

        if not reference.startswith("lighting/"):
            raise HTTPException(
                status_code=422,
                detail="Invalid image reference.",
            )

        if not is_admin(user):
            if not reference.startswith(own_prefix):
                raise HTTPException(
                    status_code=403,
                    detail=(
                        "You cannot use an image uploaded "
                        "by another employee."
                    ),
                )


# ============================================================
# GET SINGLE LIGHTING QUOTATION
# ============================================================

@router.get("/{quotation_id}")
def get_lighting_quotation(
    quotation_id: str,
    db: Session = Depends(get_db),
    user: AppUser = Depends(current_user),
):
    record = get_authorized_quotation(
        db,
        quotation_id,
        user,
    )

    return serialize_quotation(
        record
    )


# ============================================================
# UPDATE LIGHTING QUOTATION
# ============================================================

@router.put("/{quotation_id}")
def update_lighting_quotation(
    quotation_id: str,
    payload: LightingQuotationPayload,
    db: Session = Depends(get_db),
    user: AppUser = Depends(current_user),
):
    # First establish access to the quotation.
    get_authorized_quotation(
        db,
        quotation_id,
        user,
    )

    validate_quotation_image_ownership(
        payload.model_dump(mode="json"),
        user,
    )

    return update_quotation(
        db,
        quotation_id,
        payload,
        user,
    )


# ============================================================
# DELETE LIGHTING QUOTATION
# ============================================================

@router.delete(
    "/{quotation_id}",
    status_code=204,
)
def delete_lighting_quotation(
    quotation_id: str,
    db: Session = Depends(get_db),
    user: AppUser = Depends(current_user),
):
    delete_quotation(
        db,
        quotation_id,
        user,
    )

    return Response(
        status_code=204
    )
