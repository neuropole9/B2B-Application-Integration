import base64
import binascii
import os
import re
import uuid
from io import BytesIO
from pathlib import Path

from PIL import Image as PILImage
from PIL import UnidentifiedImageError

from app.modules.general_quotation.pdf_service import DEFAULT_SIGNATURE_PATH


MAX_SIGNATURE_BYTES = 2 * 1024 * 1024
MAX_SIGNATURE_PIXELS = 25_000_000
_DATA_URL_PATTERN = re.compile(
    r"data:image/(png|jpeg);base64,([A-Za-z0-9+/]+={0,2})\Z"
)
_SIGNATURE_TOKEN_PATTERN = re.compile(
    r"custom:([0-9a-f]{32})\.(png|jpeg)\Z"
)


def decode_signature_data_url(data_url: str) -> tuple[bytes, str]:
    if len(data_url) > 3 * 1024 * 1024:
        raise ValueError("Signature image must be no larger than 2 MB.")

    match = _DATA_URL_PATTERN.fullmatch(data_url)
    if match is None:
        raise ValueError("Upload a PNG or JPEG signature image.")

    extension, encoded = match.groups()
    try:
        image_bytes = base64.b64decode(encoded, validate=True)
    except (binascii.Error, ValueError) as error:
        raise ValueError("Invalid signature image.") from error

    if len(image_bytes) > MAX_SIGNATURE_BYTES:
        raise ValueError("Signature image must be no larger than 2 MB.")

    expected_format = "PNG" if extension == "png" else "JPEG"
    try:
        with PILImage.open(BytesIO(image_bytes)) as image:
            if image.format != expected_format:
                raise ValueError("Signature image format does not match its content.")
            if image.width * image.height > MAX_SIGNATURE_PIXELS:
                raise ValueError("Signature image dimensions are too large.")
            image.verify()
    except (
        OSError,
        SyntaxError,
        UnidentifiedImageError,
        PILImage.DecompressionBombError,
    ) as error:
        raise ValueError("Invalid signature image.") from error

    return image_bytes, extension


def signature_storage_directory() -> Path:
    media_root = os.getenv("MEDIA_ROOT")
    root = (
        Path(media_root)
        if media_root
        else Path(__file__).resolve().parents[3] / "media"
    )
    return root / "invoice-signatures"


def signature_storage_path(signature_path: str | None) -> Path | None:
    if signature_path is None:
        return None
    if signature_path == "default":
        return DEFAULT_SIGNATURE_PATH

    match = _SIGNATURE_TOKEN_PATTERN.fullmatch(signature_path)
    if match is None:
        raise ValueError("Invoice signature reference is invalid.")

    file_id, extension = match.groups()
    return signature_storage_directory() / f"{file_id}.{extension}"


def save_signature_image(image_bytes: bytes, extension: str) -> str:
    file_id = uuid.uuid4().hex
    signature_path = signature_storage_directory() / f"{file_id}.{extension}"
    signature_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = signature_path.with_suffix(
        f"{signature_path.suffix}.tmp"
    )
    temporary_path.write_bytes(image_bytes)
    temporary_path.replace(signature_path)
    return f"custom:{file_id}.{extension}"


def remove_signature_image(signature_path: str | None) -> None:
    if signature_path is None or signature_path == "default":
        return
    path = signature_storage_path(signature_path)
    if path is None:
        return
    try:
        path.unlink()
    except FileNotFoundError:
        return
