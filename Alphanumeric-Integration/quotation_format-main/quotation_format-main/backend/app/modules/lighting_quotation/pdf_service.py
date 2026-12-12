
import base64
import binascii
import io
import os
import re

from decimal import Decimal, ROUND_HALF_UP
from functools import lru_cache
from pathlib import Path

from fastapi import HTTPException
from PIL import Image as PILImage

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader, simpleSplit
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas


# ============================================================
# CONFIGURATION
# ============================================================

W, H = A4
MARGIN = 42
CONTENT_BOTTOM = 93

NAVY = colors.HexColor("#183F76")
TEXT = colors.HexColor("#242424")
MUTED = colors.HexColor("#666666")
LINE = colors.HexColor("#B8B8B8")
PALE = colors.HexColor("#F5F6F8")
WHITE = colors.white

FONT = "Helvetica"
FONT_BOLD = "Helvetica-Bold"

MODULE_DIR = Path(__file__).resolve().parent
BRANDING_DIR = MODULE_DIR / "assets" / "branding"

LOGO_FILE = BRANDING_DIR / "alphanumeric_logo.png"
FRONT_PAGE_FILE = BRANDING_DIR / "frontend_page.png"
BACK_PAGE_FILE = BRANDING_DIR / "backend_page.png"

COMPANY_NAME = "ALPHANUMERIC INNOVATIONS PRIVATE LIMITED"

COMPANY_ADDRESS = (
    "East Avenue, Ayyappa Society Rd, Madhapur, Hyderabad"
)

COMPANY_CONTACT = (
    "www.alphanumericinnovations.com"
    " | sales@aniplgroup.com"
)

COMPANY_BANK = {
    "account_name": "ALPHANUMERIC INNOVATIONS PVT LTD",
    "account_number": "50200123600412",
    "bank_name": "HDFC Bank",
    "branch": "Hitech City-3",
    "ifsc": "HDFC0009607",
}

IMAGE_ROOT = Path(
    os.getenv(
        "LIGHTING_IMAGE_STORAGE_DIR",
        str(
            Path(__file__).resolve().parents[3]
            / "private_lighting"
        ),
    )
).resolve()

DEFAULT_COLUMNS = [
    {"id": "serial", "label": "S.No", "field": "serial"},
    {"id": "product", "label": "Product", "field": "product"},
    {"id": "qty", "label": "Qty", "field": "qty"},
    {"id": "price", "label": "Price", "field": "price"},
    {"id": "amount", "label": "Amount", "field": "amount"},
]

MAX_IMAGE_BYTES = 3 * 1024 * 1024
MAX_IMAGE_PIXELS = 12_000_000


# ============================================================
# TEXT AND MONEY
# ============================================================

def safe_text(value):
    return (
        str(value if value is not None else "")
        .replace("\r", " ")
        .replace("\n", " ")
        .replace("₹", "")
        .strip()
    )


def money(value):
    amount = Decimal(str(value or 0)).quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP,
    )

    sign = "-" if amount < 0 else ""
    whole, fraction = f"{abs(amount):.2f}".split(".")

    if len(whole) > 3:
        prefix = whole[:-3]
        groups = []

        while prefix:
            groups.insert(0, prefix[-2:])
            prefix = prefix[:-2]

        whole = ",".join(groups + [whole[-3:]])

    return f"{sign}{whole}.{fraction}"


def wrap_text(value, width, size=9, bold=False):
    font = FONT_BOLD if bold else FONT

    return simpleSplit(
        safe_text(value),
        font,
        size,
        max(10, width),
    ) or [""]


def draw_lines(
    pdf,
    lines,
    x,
    y,
    size=9,
    leading=13,
    bold=False,
    color=TEXT,
):
    pdf.setFillColor(color)
    pdf.setFont(
        FONT_BOLD if bold else FONT,
        size,
    )

    for line in lines:
        pdf.drawString(x, y, line)
        y -= leading

    return y


# ============================================================
# BACKGROUND REMOVAL FOR PRODUCT IMAGES
# ============================================================

@lru_cache(maxsize=1)
def get_rembg_session():
    try:
        from rembg import new_session
    except ImportError as exc:
        raise RuntimeError(
            "Automatic background removal is unavailable. "
            "Install compatible rembg and onnxruntime packages."
        ) from exc

    return new_session("u2net")


def remove_product_background(binary):
    try:
        with PILImage.open(io.BytesIO(binary)) as source:
            if source.format not in ("PNG", "JPEG", "WEBP"):
                raise ValueError("Unsupported image format")

            if (
                source.width <= 0
                or source.height <= 0
                or source.width * source.height > MAX_IMAGE_PIXELS
            ):
                raise ValueError("Invalid image dimensions")

            source.load()
            image = source.convert("RGBA")

    except (OSError, ValueError) as exc:
        raise HTTPException(
            422,
            "Invalid product image.",
        ) from exc

    alpha = image.getchannel("A")

    if alpha.getextrema()[0] < 255:
        result = image

    else:
        try:
            from rembg import remove

            input_buffer = io.BytesIO()
            image.save(input_buffer, format="PNG")

            processed = remove(
                input_buffer.getvalue(),
                session=get_rembg_session(),
            )

            with PILImage.open(io.BytesIO(processed)) as output:
                output.load()
                result = output.convert("RGBA")

        except Exception as exc:
            raise HTTPException(
                503,
                "Product background removal failed. "
                "Check rembg installation and model.",
            ) from exc

    output_buffer = io.BytesIO()
    result.save(output_buffer, format="PNG")

    return output_buffer.getvalue()


# ============================================================
# BRANDING AND SIGNATURE
# ============================================================

def load_branding_image(path, required=False):
    path = Path(path)

    if not path.is_file() or path.stat().st_size == 0:
        if required:
            raise RuntimeError(
                f"Branding image missing or empty: {path}"
            )
        return None

    try:
        with PILImage.open(path) as source:
            if source.format not in ("PNG", "JPEG", "WEBP"):
                raise ValueError("Unsupported branding format")

            if source.width * source.height > 30_000_000:
                raise ValueError("Branding image too large")

            source.load()
            image = source.convert("RGBA")

            output = io.BytesIO()
            image.save(output, format="PNG")
            output.seek(0)

            return ImageReader(output)

    except (OSError, ValueError) as exc:
        raise RuntimeError(
            f"Unable to load branding image: {path}"
        ) from exc


def default_signature_reader():
    configured = os.getenv(
        "LIGHTING_SIGNATURE_FILE",
        "",
    ).strip()

    if configured:
        candidate = Path(configured).resolve()

        try:
            candidate.relative_to(
                BRANDING_DIR.resolve()
            )
        except ValueError as exc:
            raise RuntimeError(
                "Signature path must be inside Branding."
            ) from exc

        return load_branding_image(
            candidate,
            required=True,
        )

    for filename in (
        "signature.png",
        "signature.jpg",
        "signature.jpeg",
        "signature.webp",
    ):
        candidate = BRANDING_DIR / filename

        if candidate.is_file():
            return load_branding_image(
                candidate,
                required=True,
            )

    return None


# ============================================================
# PRODUCT IMAGE STORAGE
# ============================================================

def read_user_image(reference):
    if not reference:
        return None

    if not isinstance(reference, str):
        raise HTTPException(
            422,
            "Invalid image reference.",
        )

    if reference.startswith("data:"):
        match = re.fullmatch(
            r"data:image/(png|jpeg|webp);base64,"
            r"([A-Za-z0-9+/=]+)",
            reference,
        )

        if not match:
            raise HTTPException(
                422,
                "Invalid image data.",
            )

        try:
            binary = base64.b64decode(
                match.group(2),
                validate=True,
            )

        except (ValueError, binascii.Error) as exc:
            raise HTTPException(
                422,
                "Invalid image encoding.",
            ) from exc

    else:
        if (
            not reference.startswith("lighting/")
            or "\\" in reference
            or "?" in reference
            or "#" in reference
            or any(
                part in ("", ".", "..")
                for part in reference.split("/")
            )
        ):
            raise HTTPException(
                422,
                "Invalid Lighting image path.",
            )

        relative = Path(reference).relative_to("lighting")
        path = (IMAGE_ROOT / relative).resolve()

        try:
            path.relative_to(IMAGE_ROOT)
        except ValueError as exc:
            raise HTTPException(
                422,
                "Invalid image path.",
            ) from exc

        if not path.is_file():
            raise HTTPException(
                404,
                "Lighting image not found.",
            )

        if path.stat().st_size > MAX_IMAGE_BYTES:
            raise HTTPException(
                413,
                "Image exceeds 3 MB.",
            )

        binary = path.read_bytes()

    if not binary or len(binary) > MAX_IMAGE_BYTES:
        raise HTTPException(
            413,
            "Image must be 3 MB or less.",
        )

    return binary


def image_reader(reference, remove_background=False):
    binary = read_user_image(reference)

    if binary is None:
        return None

    if remove_background:
        binary = remove_product_background(binary)

    try:
        with PILImage.open(io.BytesIO(binary)) as source:
            if source.format not in ("PNG", "JPEG", "WEBP"):
                raise ValueError("Unsupported image format")

            if (
                source.width * source.height
                > MAX_IMAGE_PIXELS
            ):
                raise ValueError("Image is too large")

            source.load()
            image = source.convert("RGBA")

            output = io.BytesIO()
            image.save(output, format="PNG")
            output.seek(0)

            return ImageReader(output)

    except (OSError, ValueError) as exc:
        raise HTTPException(
            422,
            "Invalid Lighting image.",
        ) from exc


def draw_reader(
    pdf,
    reader,
    x,
    y,
    width,
    height,
    fill=False,
):
    iw, ih = reader.getSize()

    scale = (
        max(width / iw, height / ih)
        if fill
        else min(width / iw, height / ih)
    )

    dw = iw * scale
    dh = ih * scale

    if fill:
        pdf.saveState()

        clip = pdf.beginPath()
        clip.rect(x, y, width, height)
        pdf.clipPath(clip, stroke=0)

    pdf.drawImage(
        reader,
        x + (width - dw) / 2,
        y + (height - dh) / 2,
        width=dw,
        height=dh,
        mask="auto",
    )

    if fill:
        pdf.restoreState()


def draw_image(
    pdf,
    reference,
    x,
    y,
    width,
    height,
    remove_background=False,
):
    reader = image_reader(
        reference,
        remove_background=remove_background,
    )

    if reader is None:
        pdf.setStrokeColor(LINE)
        pdf.rect(
            x,
            y,
            width,
            height,
            fill=0,
            stroke=1,
        )

        pdf.setFillColor(MUTED)
        pdf.setFont(FONT, 8)
        pdf.drawCentredString(
            x + width / 2,
            y + height / 2,
            "Image not uploaded",
        )
        return

    draw_reader(
        pdf,
        reader,
        x,
        y,
        width,
        height,
    )


def draw_logo(pdf):
    reader = load_branding_image(
        LOGO_FILE,
        required=True,
    )

    iw, ih = reader.getSize()
    scale = min(165 / iw, 57 / ih)

    dw = iw * scale
    dh = ih * scale

    x = W - MARGIN - dw + 20
    y = H - 8 - dh

    pdf.drawImage(
        reader,
        x,
        y,
        width=dw,
        height=dh,
        mask="auto",
    )


def draw_fixed_cover(pdf, path):
    reader = load_branding_image(
        path,
        required=True,
    )

    draw_reader(
        pdf,
        reader,
        0,
        0,
        W,
        H,
        fill=True,
    )


# ============================================================
# HEADER AND FOOTER
# ============================================================

def draw_footer(pdf, page):
    """
    Two-line footer.

    Line 1: Company name
    Line 2: Address, website and email

    Footer is positioned lower to create
    more usable content space.
    """
    pdf.saveState()

    footer_text = (
        f"{COMPANY_ADDRESS} | {COMPANY_CONTACT}"
    )

    pdf.setStrokeColor(LINE)
    pdf.setLineWidth(0.65)

    pdf.line(
        MARGIN,
        56,
        W - MARGIN,
        56,
    )

    pdf.setFillColor(TEXT)
    pdf.setFont(FONT_BOLD, 8.2)

    pdf.drawCentredString(
        W / 2,
        44,
        COMPANY_NAME,
    )

    address_size = 7.0
    available_width = W - 2 * MARGIN

    while (
        address_size > 5.5
        and stringWidth(
            footer_text,
            FONT,
            address_size,
        ) > available_width
    ):
        address_size -= 0.25

    pdf.setFont(FONT, address_size)
    pdf.drawCentredString(
        W / 2,
        31,
        footer_text,
    )

    pdf.setFillColor(MUTED)
    pdf.setFont(FONT, 7)

    pdf.drawString(
        MARGIN,
        20,
        "Auto Generated Quote",
    )

    pdf.drawRightString(
        W - MARGIN,
        20,
        f"Page {page}",
    )

    pdf.restoreState()


def draw_header(
    pdf,
    title,
    quotation_number,
    page,
    show_divider=True,
):
    draw_logo(pdf)

    pdf.setFillColor(TEXT)
    pdf.setFont(FONT_BOLD, 15)

    title_lines = wrap_text(
        title,
        W - 2 * MARGIN,
        size=15,
        bold=True,
    )

    draw_lines(
        pdf,
        title_lines[:2],
        MARGIN,
        H - 100,
        size=15,
        leading=18,
        bold=True,
    )

    if show_divider:
        pdf.setStrokeColor(LINE)
        pdf.setLineWidth(0.65)

        pdf.line(
            MARGIN,
            H - 116,
            W - MARGIN,
            H - 116,
        )

    draw_footer(pdf, page)


# ============================================================
# PAGE MANAGER AND COVERS
# ============================================================

class PdfPages:
    def __init__(self, pdf):
        self.pdf = pdf
        self.number = 0

    def begin(self):
        self.number += 1

    def finish(self):
        self.pdf.showPage()


def draw_cover(pdf, pages, data):
    pages.begin()

    # Existing cover image and automatic logo.
    draw_fixed_cover(pdf, FRONT_PAGE_FILE)
    draw_logo(pdf)

    # Quotation number at bottom-left without background card.
    quotation_number = safe_text(data.get("quotation_number"))

    if quotation_number:
        label = f"Quotation No: {quotation_number}"

        font_size = 18
        max_width = W - 2 * MARGIN

        # Prevent long quotation numbers from overflowing.
        while (
            font_size > 8
            and stringWidth(label, FONT_BOLD, font_size) > max_width
        ):
            font_size -= 0.5

        pdf.saveState()
        pdf.setFillColor(TEXT)
        pdf.setFont(FONT_BOLD, font_size)

        pdf.drawString(
            MARGIN,
            35,
            label,
        )

        pdf.restoreState()

    pages.finish()



def draw_closing(pdf, pages, data):
    pages.begin()
    draw_fixed_cover(pdf, BACK_PAGE_FILE)
    draw_logo(pdf)
    pages.finish()


# ============================================================
# DYNAMIC QUOTATION INFORMATION
# ============================================================

DEFAULT_QUOTATION_FIELDS = (
    ("quotation_number", "Quotation Number"),
    ("quotation_date", "Quotation Date"),
    ("quotation_type", "Quotation Type"),
)

DEFAULT_CLIENT_FIELDS = (
    ("name", "Customer Name"),
    ("project_name", "Project Name"),
    ("site_location", "Site Location"),
    ("phone", "Phone Number"),
    ("email", "Email Address"),
    ("address", "Customer Address"),
)


def get_quotation_fields(data):
    customer = data.get("customer") or {}
    raw = customer.get("quotation_fields")

    if not isinstance(raw, list):
        return [
            (
                label,
                (
                    data.get("quotation_number", "")
                    if field == "quotation_number"
                    else data.get("quotation_date", "")
                    if field == "quotation_date"
                    else "Lighting Quotation"
                ),
            )
            for field, label in DEFAULT_QUOTATION_FIELDS
        ]

    prepared = []

    for index, item in enumerate(raw):
        if not isinstance(item, dict):
            continue

        label = safe_text(item.get("label", ""))
        if not label:
            continue

        field = item.get("field", "custom")

        if field == "quotation_number":
            value = data.get("quotation_number", "")
        elif field == "quotation_date":
            value = data.get("quotation_date", "")
        else:
            value = item.get("value", "")

        order = item.get("order", index)

        if (
            not isinstance(order, int)
            or isinstance(order, bool)
            or order < 0
        ):
            order = index

        prepared.append(
            (order, index, label, value)
        )

    prepared.sort(
        key=lambda item: (item[0], item[1])
    )

    return [
        (label, value)
        for _, _, label, value in prepared
    ]


def get_client_fields(customer):
    raw = customer.get("fields")

    if not isinstance(raw, list):
        return [
            (label, customer.get(key, ""))
            for key, label in DEFAULT_CLIENT_FIELDS
        ]

    prepared = []

    for index, item in enumerate(raw):
        if not isinstance(item, dict):
            continue

        label = safe_text(item.get("label", ""))
        if not label:
            continue

        field = item.get("field", "custom")

        if field == "custom":
            value = item.get("value", "")
        else:
            value = customer.get(
                field,
                item.get("value", ""),
            )

        order = item.get("order", index)

        if (
            not isinstance(order, int)
            or isinstance(order, bool)
            or order < 0
        ):
            order = index

        prepared.append(
            (order, index, label, value)
        )

    prepared.sort(
        key=lambda item: (item[0], item[1])
    )

    return [
        (label, value)
        for _, _, label, value in prepared
    ]


# ============================================================
# CLIENT DETAILS PAGE WITH PAGINATION
# ============================================================

def draw_client_details(pdf, pages, data):
    customer = data.get("customer") or {}

    table_x = MARGIN
    table_width = W - 2 * MARGIN
    label_width = 205

    text_color = colors.HexColor("#242424")
    line_color = colors.HexColor("#CFCFCF")
    alternate_bg = colors.HexColor("#F3F3F3")

    font_size = 9
    leading = 12
    row_min_height = 32
    row_gap = 3

    prepared_fields = []

    def add_fields(raw_fields, source):
        if not isinstance(raw_fields, list):
            return

        for index, item in enumerate(raw_fields):
            if not isinstance(item, dict):
                continue

            label = safe_text(item.get("label", ""))

            if not label:
                continue

            field = str(
                item.get("field", "custom")
            )

            order = item.get("order", index)

            if (
                not isinstance(order, int)
                or isinstance(order, bool)
                or order < 0
            ):
                order = index

            value = item.get("value", "")

            if source == "client":
                if field != "custom":
                    value = customer.get(
                        field,
                        value,
                    )

            else:
                if field == "quotation_number":
                    value = data.get(
                        "quotation_number",
                        value,
                    )
                elif field == "quotation_date":
                    value = data.get(
                        "quotation_date",
                        value,
                    )

            prepared_fields.append({
                "label": label,
                "value": value,
                "field": field,
                "id": str(item.get("id", "")),
                "order": order,
                "sequence": len(prepared_fields),
            })

    client_fields = customer.get("fields")
    quotation_fields = customer.get("quotation_fields")

    if isinstance(client_fields, list):
        add_fields(client_fields, "client")
    else:
        for index, (label, value) in enumerate(
            get_client_fields(customer)
        ):
            prepared_fields.append({
                "label": label,
                "value": value,
                "field": "custom",
                "id": "",
                "order": index,
                "sequence": len(prepared_fields),
            })

    if isinstance(quotation_fields, list):
        add_fields(quotation_fields, "quotation")
    else:
        for index, (label, value) in enumerate(
            get_quotation_fields(data)
        ):
            prepared_fields.append({
                "label": label,
                "value": value,
                "field": "custom",
                "id": "",
                "order": index,
                "sequence": len(prepared_fields),
            })

    all_orders = [
        item["order"]
        for item in prepared_fields
    ]

    valid_shared_order = (
        len(all_orders) > 0
        and len(set(all_orders)) == len(all_orders)
    )

    if valid_shared_order:
        prepared_fields.sort(
            key=lambda item: item["order"]
        )

    else:
        preferred = {
            "project_name": 0,
            "name": 1,
            "architect_company": 2,
            "phone": 3,
            "email": 4,
            "site_location": 5,
            "quotation_number": 6,
            "quotation_date": 7,
            "quotation_type": 8,
            "address": 9,
        }

        def sort_key(item):
            identity = item["field"]

            if item["id"] == "architect_company":
                identity = "architect_company"

            return (
                preferred.get(identity, 100),
                item["sequence"],
            )

        prepared_fields.sort(key=sort_key)

    y = H - 132

    def start_page(continued=False):
        nonlocal y

        pages.begin()

        draw_logo(pdf)
        draw_footer(pdf, pages.number)

        y = H - 132

        heading = "PROJECT & CLIENT INFORMATION"

        if continued:
            heading += " (CONTINUED)"

        pdf.setFillColor(text_color)
        pdf.setFont(FONT_BOLD, 15)

        pdf.drawString(
            table_x,
            y,
            heading,
        )

        y -= 21

        pdf.setStrokeColor(line_color)
        pdf.setLineWidth(0.7)

        pdf.line(
            table_x,
            y,
            table_x + table_width,
            y,
        )

        y -= 19

    def next_page():
        pages.finish()
        start_page(continued=True)

    def ensure_space(height):
        if y - height < CONTENT_BOTTOM + 10:
            next_page()

    def detail_row(label, value, index):
        nonlocal y

        label_text = safe_text(label)
        value_text = safe_text(value) or "-"

        if not label_text:
            return

        label_lines = wrap_text(
            label_text,
            label_width - 28,
            size=font_size,
            bold=True,
        )

        value_lines = wrap_text(
            value_text,
            table_width - label_width - 25,
            size=font_size,
        )

        line_count = max(
            len(label_lines),
            len(value_lines),
        )

        row_height = max(
            row_min_height,
            12 + line_count * leading,
        )

        max_row_height = (
            H - 185 - CONTENT_BOTTOM
        )

        if row_height > max_row_height:
            raise HTTPException(
                status_code=422,
                detail=(
                    "A client or quotation field contains "
                    "too much text to fit on one A4 page."
                ),
            )

        ensure_space(row_height + row_gap)

        if index % 2 == 1:
            pdf.setFillColor(alternate_bg)

            pdf.roundRect(
                table_x,
                y - row_height,
                table_width,
                row_height,
                radius=4,
                fill=1,
                stroke=0,
            )

        text_y = y - 13

        draw_lines(
            pdf,
            label_lines,
            table_x + 15,
            text_y,
            size=font_size,
            leading=leading,
            bold=True,
            color=text_color,
        )

        draw_lines(
            pdf,
            value_lines,
            table_x + label_width,
            text_y,
            size=font_size,
            leading=leading,
            color=text_color,
        )

        y -= row_height + row_gap

    start_page()

    for index, item in enumerate(prepared_fields):
        detail_row(
            item["label"],
            item["value"],
            index,
        )

    pages.finish()


# ============================================================
# PRODUCT PAGE
# ============================================================

def draw_product(
    pdf,
    pages,
    product,
    quotation_number,
):
    """
    Product page layout.

    The top heading shows "Product Name: <entered product name>".
    Long product names are wrapped within the heading box.

    Includes:
    - Left-aligned, bordered heading.
    - Two large side-by-side product images.
    - Dynamic image height based on specifications.
    - Technical specifications table.
    - Model, quantity, price and total.
    - Lower, two-line footer.
    """

    specs = product.get("specifications") or []

    table_x = MARGIN
    table_width = W - 2 * MARGIN

    border_color = colors.HexColor("#CFCFCF")
    text_color = colors.HexColor("#242424")

    heading_font_size = 10
    header_height = 24

    section_gap = 10

    # Keep the label prominent, but show the entered product name
    # in a smaller, regular-weight font on the right.
    product_name = safe_text(product.get("product_name")) or "-"
    product_label = "Product Name:"
    product_label_size = 15
    product_value_size = 12
    product_value_leading = 16
    heading_padding = 12

    product_value_x = (
        table_x
        + heading_padding
        + stringWidth(product_label, FONT_BOLD, product_label_size)
        + stringWidth(" ", FONT, product_value_size)
    )
    product_value_width = max(
        50,
        table_x + table_width - heading_padding - product_value_x,
    )
    product_value_lines = wrap_text(
        product_name,
        product_value_width,
        size=product_value_size,
    )

    # ========================================================
    # PRODUCT HEADING POSITION
    # ========================================================

    heading_box_top = H - 73

    # Expand the heading only when the product name wraps.
    heading_box_height = max(
        40,
        25 + (len(product_value_lines) - 1) * product_value_leading + 11,
    )

    heading_box_bottom = (
        heading_box_top - heading_box_height
    )

    image_top = heading_box_bottom - 8

    preferred_image_height = 330
    minimum_image_height = 142

    # Calculate pricing height before positioning the product images and
    # specifications. Long model numbers and large monetary values must wrap
    # inside their own columns rather than aborting the PDF preview.
    pricing_column_widths = [
        table_width * 0.36,
        table_width * 0.14,
        table_width * 0.22,
        table_width * 0.28,
    ]
    pricing_cells = [
        ("Model No:", safe_text(product.get("model_number")) or "-"),
        ("Qty:", safe_text(product.get("quantity", 1))),
        ("Price:", money(product.get("unit_price", 0))),
        ("Total:", money(product.get("total", 0))),
    ]
    pricing_label_size = 8.5
    pricing_value_size = 8.0
    pricing_padding = 7
    pricing_leading = 9

    def wrap_pricing_value(value, available_width):
        """Wrap words and long model-number tokens without losing text."""
        words = safe_text(value).split()
        lines = []
        current = ""

        for word in words:
            candidate = f"{current} {word}" if current else word
            if stringWidth(candidate, FONT, pricing_value_size) <= available_width:
                current = candidate
                continue
            if current:
                lines.append(current)
                current = ""

            # A model code often has no spaces. Split it by measured width.
            while word and stringWidth(word, FONT, pricing_value_size) > available_width:
                length = 1
                while (
                    length < len(word)
                    and stringWidth(word[:length + 1], FONT, pricing_value_size)
                    <= available_width
                ):
                    length += 1
                lines.append(word[:length])
                word = word[length:]
            current = word

        if current:
            lines.append(current)
        return lines or [""]

    pricing_value_lines = []
    pricing_height = 34
    for (label, value), width in zip(pricing_cells, pricing_column_widths):
        label_width = stringWidth(label, FONT_BOLD, pricing_label_size)
        inline_width = width - 2 * pricing_padding - label_width - 4
        if stringWidth(value, FONT, pricing_label_size) <= inline_width:
            pricing_value_lines.append(None)  # Label and value share a line.
            continue

        lines = wrap_pricing_value(value, width - 2 * pricing_padding)
        pricing_value_lines.append(lines)
        pricing_height = max(
            pricing_height,
            34 + (len(lines) - 1) * pricing_leading,
        )

    # Footer divider is at 56 points.
    minimum_bottom = 69

    spec_label_width = 180

    # ========================================================
    # TABLE DRAWING HELPERS
    # ========================================================

    def draw_rectangle(x, bottom, width, height):
        pdf.setStrokeColor(border_color)
        pdf.setLineWidth(0.55)

        pdf.rect(
            x,
            bottom,
            width,
            height,
            stroke=1,
            fill=0,
        )

    def draw_horizontal(x1, x2, y):
        pdf.setStrokeColor(border_color)
        pdf.setLineWidth(0.55)
        pdf.line(x1, y, x2, y)

    def draw_vertical(x, bottom, top):
        pdf.setStrokeColor(border_color)
        pdf.setLineWidth(0.55)
        pdf.line(x, bottom, x, top)

    def draw_table_heading(title, top):
        bottom = top - header_height

        pdf.setFillColor(text_color)
        pdf.setFont(FONT_BOLD, heading_font_size)

        pdf.drawString(
            table_x + 8,
            bottom + 7,
            title,
        )

        draw_horizontal(
            table_x,
            table_x + table_width,
            bottom,
        )

    # ========================================================
    # CALCULATE TECHNICAL SPECIFICATIONS HEIGHT
    # ========================================================

    value_width = table_width - spec_label_width
    prepared = None

    for font_size, leading, minimum_height in (
        (9.0, 10.5, 16.0),
        (8.5, 10.0, 14.5),
        (8.0, 9.0, 13.0),
        (7.5, 8.4, 12.0),
    ):
        calculated_rows = []

        for spec in specs:
            if not isinstance(spec, dict):
                continue

            heading = safe_text(
                spec.get("heading", "")
            )

            value = safe_text(
                spec.get("value", "")
            )

            if not heading and not value:
                continue

            heading_lines = wrap_text(
                heading,
                spec_label_width - 18,
                size=font_size,
                bold=True,
            )

            value_lines = wrap_text(
                value,
                value_width - 18,
                size=font_size,
            )

            line_count = max(
                len(heading_lines),
                len(value_lines),
            )

            row_height = max(
                minimum_height,
                line_count * leading + 5,
            )

            calculated_rows.append(
                (
                    heading_lines,
                    value_lines,
                    row_height,
                )
            )

        rows_height = sum(
            row[2] for row in calculated_rows
        )

        specs_height = (
            header_height + rows_height
        )

        available_image_height = (
            image_top
            - specs_height
            - (2 * section_gap)
            - pricing_height
            - minimum_bottom
        )

        if available_image_height < minimum_image_height:
            continue

        image_height = min(
            preferred_image_height,
            available_image_height,
        )

        image_bottom = image_top - image_height

        specs_top = image_bottom - section_gap
        specs_bottom = specs_top - specs_height

        pricing_top = specs_bottom - section_gap
        pricing_bottom = pricing_top - pricing_height

        if pricing_bottom < minimum_bottom - 0.01:
            continue

        prepared = (
            calculated_rows,
            font_size,
            leading,
            image_height,
            image_bottom,
            specs_top,
            specs_bottom,
            specs_height,
            pricing_top,
            pricing_bottom,
        )
        break

    if prepared is None:
        raise HTTPException(
            status_code=422,
            detail=(
                "Product specifications are too long "
                "for the single-page A4 layout."
            ),
        )

    (
        rows,
        font_size,
        leading,
        image_height,
        image_bottom,
        specs_top,
        specs_bottom,
        specs_height,
        pricing_top,
        pricing_bottom,
    ) = prepared

    # ========================================================
    # START PRODUCT PAGE
    # ========================================================

    pages.begin()

    draw_logo(pdf)
    draw_footer(pdf, pages.number)

    # ========================================================
    # DYNAMIC PRODUCT NAME HEADING
    # ========================================================

    draw_rectangle(
        table_x,
        heading_box_bottom,
        table_width,
        heading_box_height,
    )

    # Use a shared baseline for natural single-line alignment.
    # The label stays slightly larger and bold; the value is smaller and regular.
    label_baseline = heading_box_top - 25
    value_baseline = label_baseline

    draw_lines(
        pdf,
        [product_label],
        table_x + heading_padding,
        label_baseline,
        size=product_label_size,
        bold=True,
        color=text_color,
    )
    draw_lines(
        pdf,
        product_value_lines,
        product_value_x,
        value_baseline,
        size=product_value_size,
        leading=product_value_leading,
        bold=False,
        color=text_color,
    )

    # ========================================================
    # TABLE 1 — TWO LARGE PRODUCT IMAGES
    # ========================================================

    draw_table_heading(
        "PRODUCT IMAGES",
        image_top,
    )

    draw_rectangle(
        table_x,
        image_bottom,
        table_width,
        image_height,
    )

    image_content_top = image_top - header_height
    image_content_height = image_height - header_height

    half_width = table_width / 2

    draw_vertical(
        table_x + half_width,
        image_bottom,
        image_content_top,
    )

    image_padding = 6

    draw_image(
        pdf,
        product.get("image_1"),
        table_x + image_padding,
        image_bottom + image_padding,
        half_width - 2 * image_padding,
        image_content_height - 2 * image_padding,
        remove_background=True,
    )

    draw_image(
        pdf,
        product.get("image_2"),
        table_x + half_width + image_padding,
        image_bottom + image_padding,
        half_width - 2 * image_padding,
        image_content_height - 2 * image_padding,
        remove_background=True,
    )

    # ========================================================
    # TABLE 2 — TECHNICAL SPECIFICATIONS
    # ========================================================

    draw_table_heading(
        "TECHNICAL SPECIFICATIONS",
        specs_top,
    )

    draw_rectangle(
        table_x,
        specs_bottom,
        table_width,
        specs_height,
    )

    specs_content_top = specs_top - header_height

    draw_vertical(
        table_x + spec_label_width,
        specs_bottom,
        specs_content_top,
    )

    current_y = specs_content_top

    for heading_lines, value_lines, row_height in rows:
        row_bottom = current_y - row_height

        draw_lines(
            pdf,
            heading_lines,
            table_x + 8,
            current_y - 11,
            size=font_size,
            leading=leading,
            bold=True,
            color=text_color,
        )

        draw_lines(
            pdf,
            value_lines,
            table_x + spec_label_width + 8,
            current_y - 11,
            size=font_size,
            leading=leading,
            color=text_color,
        )

        draw_horizontal(
            table_x,
            table_x + table_width,
            row_bottom,
        )

        current_y = row_bottom

    # ========================================================
    # TABLE 3 — PRODUCT PRICING
    # ========================================================

    draw_rectangle(
        table_x,
        pricing_bottom,
        table_width,
        pricing_height,
    )

    column_widths = pricing_column_widths
    cells = pricing_cells

    x = table_x

    for index, (label, value) in enumerate(cells):
        width = column_widths[index]

        if index > 0:
            draw_vertical(
                x,
                pricing_bottom,
                pricing_top,
            )

        label_size = pricing_label_size
        value_size = pricing_label_size
        padding = pricing_padding
        label_width = stringWidth(label, FONT_BOLD, label_size)

        pdf.setFillColor(text_color)
        pdf.setFont(FONT_BOLD, label_size)

        value_lines = pricing_value_lines[index]
        if value_lines is None:
            baseline = (
                pricing_bottom + (pricing_height - label_size) / 2 + 1
            )
            pdf.drawString(x + padding, baseline, label)
            pdf.setFont(FONT, value_size)
            pdf.drawString(
                x + padding + label_width + 4,
                baseline,
                value,
            )
        else:
            pdf.drawString(x + padding, pricing_top - 12, label)
            pdf.setFont(FONT, pricing_value_size)
            for line_number, line in enumerate(value_lines):
                pdf.drawString(
                    x + padding,
                    pricing_top - 24 - line_number * pricing_leading,
                    line,
                )

        x += width

    pages.finish()


# ============================================================
# BOQ COLUMN CONFIGURATION
# ============================================================

def get_boq_columns(data):
    commercial = data.get("commercial") or {}
    columns = commercial.get("boq_columns")

    if not isinstance(columns, list) or not columns:
        return DEFAULT_COLUMNS

    return columns


def boq_cell_value(product, index, column):
    field = column["field"]

    if field == "serial":
        return str(index + 1)

    if field == "product":
        return safe_text(
            product.get("product_name")
        )

    if field == "model":
        return safe_text(
            product.get("model_number")
        )

    if field == "qty":
        return safe_text(
            product.get("quantity")
        )

    if field == "price":
        return money(
            product.get("unit_price")
        )

    if field == "amount":
        return money(
            product.get("total")
        )

    if field == "custom":
        return safe_text(
            (product.get("boq_values") or {}).get(
                column["id"],
                "",
            )
        )

    return ""


def get_column_widths(columns):
    weights = {
        "serial": 0.55,
        "product": 2.6,
        "model": 1.5,
        "qty": 0.65,
        "price": 1.25,
        "amount": 1.4,
        "custom": 1.3,
    }

    total = sum(
        weights.get(column["field"], 1)
        for column in columns
    )

    available = W - 2 * MARGIN

    return [
        available
        * weights.get(column["field"], 1)
        / total
        for column in columns
    ]


# ============================================================
# PRODUCTS BOQ
# ============================================================

def draw_boq(pdf, pages, data):
    products = data.get("products") or []
    number = data.get("quotation_number", "")

    columns = get_boq_columns(data)
    widths = get_column_widths(columns)

    positions = [MARGIN]

    for width in widths:
        positions.append(positions[-1] + width)

    table_width = W - 2 * MARGIN

    font_size = (
        7.5 if len(columns) <= 6 else 6.5
    )
    leading = font_size + 3

    pages.begin()

    draw_header(
        pdf,
        "PRODUCTS BOQ",
        number,
        pages.number,
    )

    def borders(y, height):
        pdf.setStrokeColor(LINE)
        pdf.setLineWidth(0.5)

        pdf.rect(
            MARGIN,
            y - height,
            table_width,
            height,
            fill=0,
            stroke=1,
        )

        for x in positions[1:-1]:
            pdf.line(
                x,
                y,
                x,
                y - height,
            )

    def table_header(y):
        wrapped = [
            wrap_text(
                column["label"],
                width - 8,
                size=font_size,
                bold=True,
            )
            for column, width
            in zip(columns, widths)
        ]

        height = max(
            29,
            9 + max(
                len(lines)
                for lines in wrapped
            ) * leading,
        )

        pdf.setFillColor(PALE)
        pdf.rect(
            MARGIN,
            y - height,
            table_width,
            height,
            fill=1,
            stroke=0,
        )

        borders(y, height)

        for index, lines in enumerate(wrapped):
            draw_lines(
                pdf,
                lines,
                positions[index] + 4,
                y - 12,
                size=font_size,
                leading=leading,
                bold=True,
            )

        return y - height

    y = table_header(H - 150)

    for index, product in enumerate(products):
        wrapped = [
            wrap_text(
                boq_cell_value(
                    product,
                    index,
                    column,
                ),
                width - 8,
                size=font_size,
            )
            for column, width
            in zip(columns, widths)
        ]

        height = max(
            29,
            10 + max(
                len(lines)
                for lines in wrapped
            ) * leading,
        )

        if height > H - 150 - CONTENT_BOTTOM - 40:
            raise HTTPException(
                422,
                "BOQ row contains too much text for A4.",
            )

        if y - height < 145:
            pages.finish()
            pages.begin()

            draw_header(
                pdf,
                "PRODUCTS BOQ (CONTINUED)",
                number,
                pages.number,
            )

            y = table_header(H - 150)

        borders(y, height)

        for cell_index, lines in enumerate(wrapped):
            draw_lines(
                pdf,
                lines,
                positions[cell_index] + 4,
                y - 12,
                size=font_size,
                leading=leading,
            )

        y -= height

    commercial = data.get("commercial") or {}

    totals = [
        (
            "Subtotal",
            commercial.get("subtotal", 0),
        )
    ]

    discount = Decimal(
        str(
            commercial.get("discount_amount", 0) or 0
        )
    )

    if discount > 0:
        totals.append(
            ("Discount", -discount)
        )

    gst_enabled = bool(
        commercial.get("gst_enabled", False)
    )

    if gst_enabled:
        totals.append(
            (
                "GST (18%)",
                commercial.get("gst_amount", 0),
            )
        )

    totals.append(
        (
            "Grand Total",
            commercial.get("grand_total", 0),
        )
    )

    totals_gap = 6
    totals_height = len(totals) * 30

    if (
        y - totals_gap - totals_height
        < CONTENT_BOTTOM
    ):
        pages.finish()
        pages.begin()

        draw_header(
            pdf,
            "COMMERCIAL SUMMARY",
            number,
            pages.number,
        )

        y = H - 153
    else:
        y -= totals_gap

    divider_x = W - MARGIN - 145

    for label, amount in totals:
        height = 30
        is_grand = label == "Grand Total"

        if is_grand:
            pdf.setFillColor(PALE)
            pdf.rect(
                MARGIN,
                y - height,
                table_width,
                height,
                fill=1,
                stroke=0,
            )

        pdf.setStrokeColor(LINE)
        pdf.rect(
            MARGIN,
            y - height,
            table_width,
            height,
            fill=0,
            stroke=1,
        )

        pdf.line(
            divider_x,
            y,
            divider_x,
            y - height,
        )

        pdf.setFillColor(TEXT)
        pdf.setFont(
            FONT_BOLD if is_grand else FONT,
            9,
        )

        pdf.drawRightString(
            divider_x - 10,
            y - 19,
            label,
        )

        pdf.drawRightString(
            W - MARGIN - 8,
            y - 19,
            money(amount),
        )

        y -= height

    if (
        not gst_enabled
        and y - 20 >= CONTENT_BOTTOM
    ):
        pdf.setFillColor(MUTED)
        pdf.setFont(FONT, 8)

        pdf.drawString(
            MARGIN,
            y - 18,
            "Note: Excluding GST",
        )

    pages.finish()


# ============================================================
# SELECTED TERMS & CONDITIONS
# ============================================================

def prepare_selected_terms(data):
    raw_terms = data.get("terms_and_conditions") or []
    selected = []

    for index, term in enumerate(raw_terms):
        if isinstance(term, str):
            text = term
            enabled = True
            order = index

        elif isinstance(term, dict):
            text = term.get("text", "")
            enabled = term.get("selected", True)
            order = term.get("order", index)

        else:
            continue

        if (
            enabled is True
            and isinstance(text, str)
            and text.strip()
        ):
            if (
                not isinstance(order, int)
                or isinstance(order, bool)
                or order < 0
            ):
                order = index

            selected.append(
                (
                    order,
                    index,
                    text.strip(),
                )
            )

    selected.sort(
        key=lambda item: (item[0], item[1])
    )

    return [
        item[2]
        for item in selected
    ]


def draw_terms(pdf, pages, data):
    number = data.get("quotation_number", "")
    terms = prepare_selected_terms(data)

    pages.begin()

    def draw_terms_header():
        draw_header(
            pdf,
            "TERMS & CONDITIONS",
            number,
            pages.number,
        )

    draw_terms_header()
    y = H - 156

    def ensure_space(height):
        nonlocal y

        if y - height < CONTENT_BOTTOM:
            pages.finish()
            pages.begin()
            draw_terms_header()
            y = H - 156

    for term_number, term in enumerate(
        terms,
        start=1,
    ):
        paragraphs = term.replace(
            "\r\n",
            "\n",
        ).replace(
            "\r",
            "\n",
        ).split("\n")

        first_line = True

        for paragraph in paragraphs:
            paragraph = paragraph.strip()

            if not paragraph:
                ensure_space(5)
                y -= 5
                continue

            indent = 0 if first_line else 18

            prefix = (
                f"{term_number}. "
                if first_line
                else "- "
            )

            lines = wrap_text(
                prefix + paragraph,
                W - 2 * MARGIN - indent,
                size=9,
            )

            for line in lines:
                ensure_space(14)

                pdf.setFillColor(TEXT)
                pdf.setFont(FONT, 9)

                pdf.drawString(
                    MARGIN + indent,
                    y,
                    line,
                )

                y -= 14

            first_line = False

        ensure_space(13)
        y -= 13

    pages.finish()


# ============================================================
# BANK DETAILS AND AUTHORIZED SIGNATURE
# ============================================================

def draw_bank(pdf, pages, data):
    pages.begin()

    draw_logo(pdf)
    draw_footer(pdf, pages.number)

    y = H - 170

    pdf.setFillColor(TEXT)
    pdf.setFont(FONT, 10)

    pdf.drawString(
        MARGIN,
        y,
        "Thanking you",
    )

    y -= 63

    pdf.setFont(FONT_BOLD, 10)

    pdf.drawString(
        MARGIN,
        y,
        COMPANY_NAME,
    )

    signature = data.get("signature_image")

    if signature:
        reader = image_reader(
            signature,
            remove_background=False,
        )
    else:
        reader = default_signature_reader()

    if reader is not None:
        draw_reader(
            pdf,
            reader,
            MARGIN,
            y - 88,
            185,
            70,
        )

    y -= 100

    pdf.setFont(FONT_BOLD, 9)

    pdf.drawString(
        MARGIN,
        y,
        "Authorized Signatory",
    )

    y -= 76

    pdf.setFont(FONT_BOLD, 13)

    pdf.drawString(
        MARGIN,
        y,
        "BANK DETAILS",
    )

    y -= 18

    rows = [
        (
            "Account Name",
            COMPANY_BANK["account_name"],
        ),
        (
            "Account Number",
            COMPANY_BANK["account_number"],
        ),
        (
            "Bank Name",
            COMPANY_BANK["bank_name"],
        ),
        (
            "IFSC Code",
            COMPANY_BANK["ifsc"],
        ),
        (
            "Branch Name",
            COMPANY_BANK["branch"],
        ),
    ]

    table_width = W - 2 * MARGIN
    label_width = 170
    row_height = 35

    for index, (label, value) in enumerate(rows):
        if index % 2 == 0:
            pdf.setFillColor(PALE)

            pdf.rect(
                MARGIN,
                y - row_height,
                table_width,
                row_height,
                fill=1,
                stroke=0,
            )

        pdf.setStrokeColor(LINE)

        pdf.rect(
            MARGIN,
            y - row_height,
            table_width,
            row_height,
            fill=0,
            stroke=1,
        )

        pdf.line(
            MARGIN + label_width,
            y,
            MARGIN + label_width,
            y - row_height,
        )

        pdf.setFillColor(TEXT)
        pdf.setFont(FONT_BOLD, 9)

        pdf.drawString(
            MARGIN + 9,
            y - 22,
            label,
        )

        draw_lines(
            pdf,
            wrap_text(
                value,
                table_width - label_width - 18,
                size=9,
            )[:2],
            MARGIN + label_width + 9,
            y - 20,
            size=9,
            leading=11,
        )

        y -= row_height

    pages.finish()


# ============================================================
# MAIN PDF GENERATOR
# ============================================================

def create_lighting_pdf(data):
    output = io.BytesIO()

    pdf = canvas.Canvas(
        output,
        pagesize=A4,
        pageCompression=1,
    )

    pdf.setTitle(
        "Lighting Quotation - "
        + safe_text(data.get("quotation_number"))
    )

    pdf.setAuthor(COMPANY_NAME)

    pages = PdfPages(pdf)

    # Front cover.
    draw_cover(pdf, pages, data)

    # Project and client information.
    draw_client_details(pdf, pages, data)

    # Individual product pages.
    for product in data.get("products") or []:
        draw_product(
            pdf,
            pages,
            product,
            data.get("quotation_number", ""),
        )

    # Products BOQ.
    draw_boq(pdf, pages, data)

    # Selected terms and conditions.
    draw_terms(pdf, pages, data)

    # Signature and bank details.
    draw_bank(pdf, pages, data)

    # Back cover.
    draw_closing(pdf, pages, data)

    pdf.save()

    return output.getvalue()
