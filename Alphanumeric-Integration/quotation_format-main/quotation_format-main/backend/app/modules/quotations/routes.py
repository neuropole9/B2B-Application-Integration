from __future__ import annotations
import os, io, json, uuid
from pathlib import Path
from collections import Counter
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from fastapi import APIRouter, HTTPException, Response, Request, Depends
from pydantic import BaseModel, Field
from reportlab.lib import colors
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from typing import Optional

# Use Calibri where licensed font files are available on the backend host.
# Otherwise retain Helvetica so PDF generation remains reliable on a VPS.
def _pdf_font_family():
    font_dir = os.getenv('PDF_FONT_DIR', '').strip()
    candidates = []
    if font_dir:
        candidates.append(Path(font_dir))
    candidates.extend([
        Path(__file__).resolve().parent / 'assets' / 'fonts',
        Path('C:/Windows/Fonts'),
        Path('/usr/local/share/fonts/truetype/msttcorefonts'),
        Path('/usr/share/fonts/truetype/msttcorefonts'),
    ])
    for directory in candidates:
        regular, bold = directory / 'calibri.ttf', directory / 'calibrib.ttf'
        if regular.is_file() and bold.is_file():
            try:
                pdfmetrics.registerFont(TTFont('AppCalibri', str(regular)))
                pdfmetrics.registerFont(TTFont('AppCalibri-Bold', str(bold)))
                pdfmetrics.registerFontFamily('AppCalibri', normal='AppCalibri', bold='AppCalibri-Bold')
                return 'AppCalibri', 'AppCalibri-Bold'
            except (OSError, ValueError):
                continue
    return 'Helvetica', 'Helvetica-Bold'

PDF_FONT_REGULAR, PDF_FONT_BOLD = _pdf_font_family()

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from reportlab.lib.utils import simpleSplit
from reportlab.lib.utils import ImageReader
from PIL import Image as PILImage, UnidentifiedImageError
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, KeepTogether, PageBreak, Image
from xml.sax.saxutils import escape
from .catalog import PRODUCTS, PRODUCT_MAP, FINISHES
# Sensor SENSOR-01 is defined in catalog.py, alongside other products.
# Map stable LOFT product IDs to manufacturer SKUs. Do not modify IDs, prices or database rows.
# Sequence follows SWITCHES in catalog.py (the 29th product lacks an image in the 31-page catalogue).
PANEL_SKUS = (
    'BL1PP', 'BL4SSP', 'BL2SP', 'BL1CP', 'BL4SP', 'BL2CP', 'BL1KP',
    'BL4S1PP', 'BL4S2S1FP', 'BL8SP', 'BL6S1WDP', 'BL6S1WCP',
    'BL4S2DP', 'BL4S1KP', 'BL4S2PP', 'BL4S2S1F1PP', 'BL4S2S2FP',
    'BL8S1PP', 'BL6S1WD1PP', 'BL6S1WC1PP', 'BL4S2D1PP', 'BL10SP',
    'BL8S1WDP', 'BL6S2DP', 'BL6S1F1DP', 'BL8S1FP', 'BL8S1WCP', 'BL8S1KP'
)
IMAGE_META = {f'LOFT-S{i:02d}': {'manufacturer_sku': sku}
              for i, sku in enumerate(PANEL_SKUS, start=1)}
LOGO_FILE = Path(__file__).parent / 'assets' / 'branding' / 'anipl_logo.png'
COVER_BG_FILE = LOGO_FILE.parent / 'automation_front_cover_background.png'
CLOSING_BG_FILE = LOGO_FILE.parent / 'automation_back_cover_background.png'
TECHNICAL_FILE = Path(__file__).parent / 'assets' / 'catalogue' / 'technical' / 'technical_reference.json'
try:
    raw_technical = json.loads(TECHNICAL_FILE.read_text(encoding='utf-8-sig'))
    TECHNICAL_BY_SKU = {entry['manufacturer_sku']: entry for entry in raw_technical.get('products', [])
                        if entry.get('manufacturer_sku')}
except (OSError, ValueError, TypeError):
    TECHNICAL_BY_SKU = {}


STANDARD_TERMS = [{'id': 'validity',
  'text': 'Quotation shall remain valid for 15 days from the date of quotation unless otherwise stated. '
          'Prices and commercial terms may be revised after expiry of the validity period.',
  'title': 'Quotation validity'},
 {'id': 'delivery',
  'text': 'Delivery time 2 to 3 weeks against advance payment.',
  'title': 'Delivery period'},
 {'id': 'advance', 'text': '50% advance along with Purchase Order.', 'title': 'Advance payment'},
 {'id': 'dispatch', 'text': '40% before dispatch of material.', 'title': 'Before dispatch'},
 {'id': 'balance',
  'text': '10% balance against delivery / commissioning, as applicable.',
  'title': 'Balance payment'},
 {'id': 'tax',
  'text': 'GST and other statutory taxes/duties shall be charged as applicable unless specifically stated '
          'otherwise.',
  'title': 'Statutory taxes'},
 {'id': 'warranty',
  'text': 'Manufacturer warrants supplied panels against manufacturing defects and defective workmanship for '
          '12 months from commissioning or 18 months from dispatch, whichever occurs earlier, unless stated '
          'otherwise.',
  'title': 'Warranty'},
 {'id': 'variations',
  'text': 'Any change in specifications, design, component make, rating, quantity or accessories after order '
          'confirmation shall be treated as a variation.',
  'title': 'Scope variations'},
 {'id': 'client',
  'text': 'Client shall provide safe site access, required site facilities, electricity where applicable, '
          'timely approvals and necessary permissions.',
  'title': 'Client responsibilities'},
 {'id': 'testing',
  'text': 'Testing and commissioning shall be performed in accordance with agreed specifications and '
          'applicable standards.',
  'title': 'Testing and commissioning'},
 {'id': 'amc',
  'text': 'AMC and cloud subscription services, hardware exclusions, usage allowances and renewal charges '
          'apply only where expressly included in the quotation.',
  'title': 'AMC and cloud subscription'},
 {'id': 'confidentiality',
  'text': 'Both parties shall maintain confidentiality regarding technical, commercial and financial '
          'information received in connection with the project, except where disclosure is required by law.',
  'title': 'Confidentiality'}]
DEFAULT_BANK = {'account_name': 'ALPHANUMERIC INNOVATIONS PVT LTD',
 'account_number': '50200123600412',
 'branch': 'Hitech City-3',
 'ifsc': 'HDFC0009607'}

# Finish images for products 1-4 are resolved from variant_map.json.
# Existing catalogue product IDs remain unchanged for saved inquiry compatibility.
def normalize_panel_finish(value):
    return '-'.join(str(value or '').strip().lower().split())


def read_variant_map():
    try:
        data = json.loads((ASSETS / 'variant_map.json').read_text(encoding='utf-8-sig'))
        entries = data.get('products', {})
        return entries if isinstance(entries, dict) else {}
    except (OSError, ValueError, TypeError):
        return {}


def variant_image_relative(product_id, finish):
    info = read_variant_map().get(product_id, {})
    if not isinstance(info, dict):
        return None
    rel = info.get('finishes', {}).get(normalize_panel_finish(finish))
    if not isinstance(rel, str):
        return None
    # Resolve only files within the public catalogue asset directory.
    candidate = (ASSETS / rel).resolve()
    try:
        candidate.relative_to(ASSETS.resolve())
    except ValueError:
        return None
    if candidate.suffix.lower() != '.png' or not candidate.is_file():
        return None
    return candidate.relative_to(ASSETS.resolve()).as_posix()


def product_image_file(product_id: str, board=None):
    if product_id in read_variant_map():
        finish = (board or {}).get('finish')
        if finish:
            relative = variant_image_relative(product_id, finish)
            if relative:
                return ASSETS / relative
        # A board with no chosen finish should still show a representative image.
        # Prefer the original catalogue photograph; otherwise the Noir finish.
        sku = IMAGE_META.get(product_id, {}).get('manufacturer_sku')
        if sku:
            original = ASSETS / 'products' / f'{sku}.png'
            if original.is_file():
                return original
        for fallback in ('noir', 'alvis', 'argenta'):
            relative = variant_image_relative(product_id, fallback)
            if relative:
                return ASSETS / relative
        return None

    # The 13 accessory photos are named by their stable catalogue IDs.
    if product_id in {f'LOFT-A{i:02d}' for i in range(1, 14)}:
        candidate = ASSETS / 'products' / f'{product_id}.png'
        return candidate if candidate.is_file() else None

    if product_id in ('SENSOR-01', 'SENSOR-O1'):
        path = ASSETS / 'products' / 'SENSOR-01.jpeg'
        return path if path.is_file() else None
    sku = IMAGE_META.get(product_id, {}).get('manufacturer_sku')
    if not sku:
        return None
    candidate = ASSETS / 'products' / f'{sku}.png'
    return candidate if candidate.is_file() else None


def catalogue_image_url(product_id):
    if product_id in read_variant_map():
        for finish in ('noir', 'alvis', 'argenta', *read_variant_map()[product_id].get('finishes', {})):
            rel = variant_image_relative(product_id, finish)
            if rel:
                return '/api/catalogue-images/' + rel, 'variant'
        return None, 'unavailable'
    path = product_image_file(product_id)
    if path:
        rel = path.resolve().relative_to(ASSETS.resolve()).as_posix()
        return '/api/catalogue-images/' + rel, 'catalogue'
    return None, 'unavailable'


# Share the Project Management PostgreSQL connection and Clerk authorization.
from app.db.session import SessionLocal as Session
from app.modules.quotations.models import Inquiry
from app.modules.projects.models import Project, ProjectMember
from app.modules.users.models import User as AppUser
from app.core.security import CurrentUser
from sqlalchemy import select

def current_user(clerk_user_id: CurrentUser) -> AppUser:
    with Session() as db:
        user = db.execute(select(AppUser).where(AppUser.clerk_user_id == clerk_user_id)).scalar_one_or_none()
        if user is None or not user.is_active:
            raise HTTPException(403, 'Account not registered or disabled')
        # Return ORM data without committing changes or refreshing auth from Clerk.
        return user

def require_quotation_admin(user: AppUser = Depends(current_user)) -> AppUser:
    if user.role not in ('admin', 'super_admin'):
        raise HTTPException(403, 'Quotation administrator access required')
    return user

def authorized_inquiry(db, inquiry_id: str, user: AppUser):
    inquiry = get_or_404(db, inquiry_id)
    if user.role not in ('admin', 'super_admin') and inquiry.created_by != user.clerk_user_id:
        raise HTTPException(404, 'Inquiry not found')
    return inquiry

class InquiryPayload(BaseModel):
    customer:dict=Field(default_factory=dict)
    floors:list=Field(default_factory=list)
    items:list=Field(default_factory=list)
    terms:dict=Field(default_factory=lambda: {'discount_amount': 0, 'tax_percent': 18, 'gst_enabled': False, 'shipping': 0, 'notes': ''})
    status:str='Draft'

# Existing `/api/...` paths are preserved for the quotation workspace.
router = APIRouter(dependencies=[Depends(current_user)])
ASSETS = Path(__file__).parent / 'assets' / 'catalogue'

# Signature artwork is private server-side data, not part of public catalogue static files.
SIGNATURE_DIR = Path(os.getenv('SIGNATURE_STORAGE_DIR', str(Path(__file__).resolve().parents[3] / 'private_signatures')))
SIGNATURE_LIMIT = 2 * 1024 * 1024

@router.put('/api/inquiries/{inquiry_id}/signature')
async def upload_signature(inquiry_id: str, request: Request, user: AppUser = Depends(current_user)):
    with Session() as db:
        authorized_inquiry(db, inquiry_id, user)
    if request.headers.get('content-type', '').split(';')[0] not in ('image/png', 'image/jpeg'):
        raise HTTPException(415, 'Upload a PNG or JPEG signature image')
    raw = await request.body()
    if not raw or len(raw) > SIGNATURE_LIMIT:
        raise HTTPException(413, 'Signature image must be 2 MB or less')
    try:
        with PILImage.open(io.BytesIO(raw)) as im:
            im.verify()
        with PILImage.open(io.BytesIO(raw)) as im:
            if im.format not in ('PNG', 'JPEG') or im.width > 4000 or im.height > 4000:
                raise ValueError('Unsupported image')
            im.load()
            out = io.BytesIO()
            im.convert('RGBA').save(out, format='PNG')
    except (UnidentifiedImageError, OSError, ValueError, PILImage.DecompressionBombError):
        raise HTTPException(422, 'Invalid signature image')
    SIGNATURE_DIR.mkdir(parents=True, exist_ok=True)
    (SIGNATURE_DIR / f'{inquiry_id}.png').write_bytes(out.getvalue())
    return {'uploaded': True}

@router.delete('/api/inquiries/{inquiry_id}/signature')
def delete_signature(inquiry_id: str, user: AppUser = Depends(current_user)):
    with Session() as db:
        authorized_inquiry(db, inquiry_id, user)
    (SIGNATURE_DIR / f'{inquiry_id}.png').unlink(missing_ok=True)
    return Response(status_code=204)

@router.get('/api/inquiries/{inquiry_id}/signature')
def read_signature(inquiry_id: str, user: AppUser = Depends(current_user)):
    with Session() as db:
        authorized_inquiry(db, inquiry_id, user)
    image_path = SIGNATURE_DIR / f'{inquiry_id}.png'
    if not image_path.is_file():
        raise HTTPException(404, 'Signature not uploaded')
    return Response(content=image_path.read_bytes(), media_type='image/png',
                    headers={'Cache-Control': 'no-store'})

@router.get('/api/quotation-terms')
def quotation_terms():
    return {'terms': STANDARD_TERMS, 'bank': DEFAULT_BANK}

def normalize_inquiry_status(value):
    # Preserve legacy records; don't falsely mark historical work as Completed.
    return value if value in ('Draft', 'Pending', 'Completed') else 'Pending'


 
def serialize(x):
    return {
        "id": x.id,
        "project_id": x.project_id,
        "customer": x.customer,
        "floors": x.floors,
        "items": x.items,
        "terms": x.terms,
        "status": normalize_inquiry_status(x.status),
        "created_at": x.created_at.isoformat(),
        "updated_at": x.updated_at.isoformat(),
        "created_by": x.created_by,
    }

def serialize_with_creator(db, inquiry: Inquiry, user: AppUser) -> dict:
    record = serialize(inquiry)
    # The admin workspace displays human-readable creator information.
    # Legacy records may have missing Clerk IDs or deleted users.
    if user.role in ('admin', 'super_admin'):
        creator = db.execute(
            select(AppUser).where(AppUser.clerk_user_id == inquiry.created_by)
        ).scalar_one_or_none() if inquiry.created_by else None
        record['created_by_name'] = creator.full_name if creator else None
        record['created_by_email'] = creator.email if creator else None
    return record


def get_or_404(session, id):
    item=session.get(Inquiry,id)
    if not item:raise HTTPException(404,'Inquiry not found')
    return item

def num(value,lo=0,hi=100000000):
    try:
        v=Decimal(str(value))
        if not v.is_finite() or v<lo or v>hi:raise ValueError()
        return v
    except (ValueError, TypeError, ArithmeticError):raise HTTPException(422,'Invalid numeric value')

def effective_module(catalogue_module, selected=None):
    """Use an explicit 6M/8M choice when provided; retain ambiguous legacy data honestly."""
    raw = str(catalogue_module or '').upper().replace(' ', '')
    if '6' in raw and '8' in raw:
        if selected in ('6M', '8M'):
            return selected
        return '6&8M'
    if raw in ('2M', '4M', '6M', '8M'):
        return raw
    return str(catalogue_module or '').strip()

def board_lines(data):
    """Derive each billed panel from room configuration; never bill an unassigned board."""
    lines=[]
    for floor in data.get('floors',[]):
        for room in floor.get('rooms',[]):
            for board in room.get('boards',[]):
                pid=board.get('product_id')
                if not pid:
                    continue
                product=PRODUCT_MAP.get(pid)
                if not product or product['category']!='Switch Panel':
                    raise HTTPException(422,'Board must reference a valid switch-panel product')
                q=num(board.get('quantity',1),1,1000)
                if q!=q.to_integral_value():raise HTTPException(422,'Board quantity must be an integer')
                rate=num(board.get('unit_price',product['srp']))
                discount=num(board.get('discount_percent',0),0,100)
                lines.append({'source':'board','board_id':board.get('id'),'floor':floor.get('name',''),
                    'room':room.get('name',''),'product_id':pid,'name':product['name'],
                    'modules':effective_module(product['modules'], board.get('module')),'quantity':int(q),'unit_price':float(rate),
                    'discount_percent':float(discount),'finish':str(board.get('finish',''))[:100]})
    return lines

def sensor_lines(data):
    """Bill only catalogue-selected room sensors; preserve old free-text notes without guessing prices."""
    lines=[]
    for floor in data.get('floors', []):
        for room in floor.get('rooms', []):
            for sensor in room.get('sensors', []):
                product_id=sensor.get('product_id')
                if not product_id:
                    continue
                product=PRODUCT_MAP.get(product_id)
                if not product or product.get('category') not in ('Sensor', 'Sensors'):
                    raise HTTPException(422,'Invalid sensor product ID')
                q=num(sensor.get('quantity',1),1,1000)
                if q!=q.to_integral_value(): raise HTTPException(422,'Sensor quantity must be an integer')
                lines.append({'source':'sensor','floor':floor.get('name',''),'room':room.get('name',''),
                    'product_id':product_id,'name':product['name'],'modules':'',
                    'quantity':int(q),'unit_price':float(num(sensor.get('unit_price',product['srp']))),
                    'discount_percent':float(num(sensor.get('discount_percent',0),0,100)),'finish':''})
    return lines

def consolidate_boq_lines(lines):
    """Summarize identical commercial items without changing per-line money arithmetic.

    Different prices or discounts stay on separate BOQ rows. Visual customizations do not split products.
    Locations and individual boards are preserved in source configuration.
    """
    grouped = {}
    for item in lines:
        key = (str(item['name']).strip().casefold(), str(item.get('modules','')).strip().casefold(), str(item['unit_price']),
               str(item['discount_percent']))
        if key not in grouped:
            grouped[key] = {**item, 'quantity': 0, 'total': 0.0,
                            'floor': '', 'room': '', 'board_id': None,
                            'source': 'summary', 'finish': ''}
        row = grouped[key]
        row['quantity'] += item['quantity']
        # Use summed, previously rounded commercial line totals.
        row['total'] = float(Decimal(str(row['total'])) + Decimal(str(item['total'])))
    return list(grouped.values())
def calculate(data):
    lines = []
    subtotal = Decimal('0.00')
    manual = []

    # ---------------------------------------
    # 1. MANUAL PRODUCTS / ACCESSORIES
    # ---------------------------------------

    for item in data.get('items', []):
        product = PRODUCT_MAP.get(item.get('product_id'))

        if not product:
            raise HTTPException(
                422,
                f"Unknown product ID in quotation items: "
                f"{item.get('product_id')!r}. "
                "Check catalog.py and saved quotation items."
            )

        q = num(item.get('quantity', 1), 1, 100000)

        if q != q.to_integral_value():
            raise HTTPException(
                422,
                'Quantity must be an integer'
            )

        manual.append({
            'source': 'manual',
            'product_id': product['id'],
            'name': product['name'],
            'modules': effective_module(product['modules']),
            'quantity': int(q),
            'unit_price': float(
                num(item.get('unit_price', product['srp']))
            ),
            'discount_percent': float(
                num(item.get('discount_percent', 0), 0, 100)
            ),
            'finish': str(item.get('finish', ''))[:100]
        })

    # ---------------------------------------
    # 2. BOARDS, SENSORS AND ACCESSORIES
    # ---------------------------------------

    all_items = (
        board_lines(data)
        + sensor_lines(data)
        + manual
    )

    for item in all_items:

        quantity = Decimal(str(item['quantity']))

        unit_price = Decimal(str(item['unit_price']))

        discount = Decimal(str(item['discount_percent']))

        amount = (
            quantity
            * unit_price
            * (Decimal('100') - discount)
            / Decimal('100')
        ).quantize(
            Decimal('0.01'),
            rounding=ROUND_HALF_UP
        )

        subtotal += amount

        lines.append({
            **item,
            'total': float(amount)
        })

    # ---------------------------------------
    # 3. COMMERCIAL SETTINGS
    # ---------------------------------------

    terms = data.get('terms') or {}

    # Overall discount is a fixed currency amount, not a percentage.
    global_discount_amount = num(terms.get('discount_amount', 0))

    shipping = num(
        terms.get('shipping', 0)
    )

    gst_enabled = terms.get('gst_enabled', False)

    if not isinstance(gst_enabled, bool):
        raise HTTPException(
            422,
            'GST enabled must be true or false'
        )

    # Fixed GST rate
    tax_percent = Decimal('18')

    # ---------------------------------------
    # 4. OVERALL DISCOUNT CALCULATION
    # ---------------------------------------

    discount_amount = global_discount_amount.quantize(
        Decimal('0.01'), rounding=ROUND_HALF_UP
    )
    if discount_amount > subtotal:
        raise HTTPException(422, 'Overall discount cannot exceed subtotal')

    amount_after_discount = (
        subtotal - discount_amount
    ).quantize(
        Decimal('0.01'),
        rounding=ROUND_HALF_UP
    )

    # ---------------------------------------
    # 5. OPTIONAL GST CALCULATION
    # ---------------------------------------

    if gst_enabled:

        tax_amount = (
            amount_after_discount
            * tax_percent
            / Decimal('100')
        ).quantize(
            Decimal('0.01'),
            rounding=ROUND_HALF_UP
        )

    else:
        tax_amount = Decimal('0.00')

    # ---------------------------------------
    # 6. FINAL TOTAL AMOUNT
    # ---------------------------------------

    total = (
        amount_after_discount
        + tax_amount
        + shipping
    ).quantize(
        Decimal('0.01'),
        rounding=ROUND_HALF_UP
    )

    # ---------------------------------------
    # 7. RETURN QUOTATION CALCULATIONS
    # ---------------------------------------

    return {
        'lines': lines,

        'boq_lines': consolidate_boq_lines(lines),

        'subtotal': float(subtotal),

        'discount_amount': float(discount_amount),

        'gst_enabled': gst_enabled,

        'tax_percent': float(tax_percent),

        'tax_amount': float(tax_amount),

        'shipping': float(shipping),

        'total': float(total)
    }
def validate(payload):
    if payload.status not in ('Draft','Pending','Completed'):raise HTTPException(422,'Invalid status')
    if not isinstance(payload.customer.get('name',''),str):raise HTTPException(422,'Invalid customer name')
    if len(json.dumps(payload.model_dump()))>350000:raise HTTPException(413,'Inquiry too large')
    calculate(payload.model_dump())


# Accessory details transcribed from Brass Collection price list, pages 5-6.
# Unspecified fields remain unspecified; never infer ratings from a related product.
ACCESSORY_SPECIFICATIONS = {'LOFT-A01': ['Seamless Smart Home Control'], 'LOFT-A02': [], 'LOFT-A03': ['3-point wired IR hub', 'Controls AC, TV, STB, projector and amplifier', 'Hard-wired appliance control'], 'LOFT-A04': [], 'LOFT-A05': ['Lighting system control and regulation'], 'LOFT-A06': [], 'LOFT-A07': ['Bluetooth Low Energy Mesh', 'Light brightness control', 'Input: 90-250V AC, 50/60Hz', 'Output: maximum 150W resistive load'], 'LOFT-A08': ['Bluetooth Low Energy Mesh', '1 channel; 16A per channel', '200W LED load; 1500W resistive load', 'Input: 100-240V AC, 50/60Hz', 'On/off, scheduling, routines and scenes', 'Amazon Alexa voice control'], 'LOFT-A09': ['Bluetooth Low Energy Mesh', '2 channels; 16A per channel', 'Per channel: 200W LED; 1500W resistive', 'Input: 100-240V AC, 50/60Hz', 'On/off, scheduling, routines and scenes', 'Amazon Alexa voice control'], 'LOFT-A10': ['Bluetooth Low Energy Mesh', '1 curtain channel; 100W load', 'Input: 100-240V AC, 50/60Hz', 'Open/close, scheduling, routines and scenes', 'Amazon Alexa voice control'], 'LOFT-A11': ['Bluetooth Low Energy Mesh', '2 curtain channels; 100W per channel', 'Input: 100-240V AC, 50/60Hz', 'Open/close, scheduling, routines and scenes', 'Amazon Alexa voice control'], 'LOFT-A12': ['Bluetooth Low Energy Mesh', '4 channels; 200W LED and 1500W resistive per channel', 'Input: 100-240V AC, 50/60Hz', 'On/off, scheduling, routines and scenes', 'Amazon Alexa voice control'], 'LOFT-A13': ['Universal smart-home remote', 'Lighting brightness and tuning; AC and curtains', 'Scenes, individual switches, groups and fan speed', '12 keys; 3 operations each (36 options)', 'Customizable engraving']}

def accessory_description(product):
    # The Cool Master Gateway uses this supplied description, regardless of catalogue ID.
    if str(product.get("name", "")).strip().casefold() == "cool master gateway":
        return "Seamless Smart Home Control"
    details = ACCESSORY_SPECIFICATIONS.get(product.get("id"))
    if details is None:
        return product.get("description", "")
    return "; ".join(details) if details else "Technical specifications not stated in supplied catalogue"

@router.get('/api/products')
def products(category: str | None = None, q: str | None = None):
    output = []
    for product in PRODUCTS:
        if category and product['category'] != category:
            continue
        search_text = ' '.join(str(product.get(field, '')) for field in ('name', 'description', 'modules'))
        if q and q.lower() not in search_text.lower():
            continue
        image_url, image_kind = catalogue_image_url(product['id'])
        output.append({**product, 'description': accessory_description(product), **IMAGE_META.get(product['id'], {}),
                       'image_url': image_url, 'image_kind': image_kind})
    return output

@router.get('/api/finishes')
def finishes():return FINISHES
@router.get('/api/me')
def quotation_me(user: AppUser = Depends(current_user)):
    return {'clerk_user_id': user.clerk_user_id, 'email': user.email,
            'name': user.full_name, 'role': user.role, 'is_active': user.is_active}

@router.get('/api/inquiries')
def list_inquiries(user: AppUser = Depends(current_user)):
    with Session() as db:
        query = select(Inquiry)
        if user.role not in ('admin', 'super_admin'):
            query = query.where(Inquiry.created_by == user.clerk_user_id)
        records = db.execute(query.order_by(Inquiry.updated_at.desc())).scalars().all()
        return [serialize_with_creator(db, inquiry, user) for inquiry in records]

@router.post('/api/inquiries', status_code=201)
def create_inquiry(
    payload: InquiryPayload,
    project_id: Optional[int] = None,
    user: AppUser = Depends(current_user),
):
    validate(payload)

    now = datetime.now(timezone.utc)

    with Session.begin() as db:
        # Verify that the selected project really exists.
        if project_id is not None:
            project = db.get(Project, project_id)

            if project is None:
                raise HTTPException(
                    status_code=404,
                    detail="Project not found",
                )
            require_project_access(db, project, user)

        inquiry = Inquiry(
            id=str(uuid.uuid4()),
            created_at=now,
            updated_at=now,
            created_by=user.clerk_user_id,
            project_id=project_id,
            **payload.model_dump(),
        )

        db.add(inquiry)
        db.flush()

        return serialize(inquiry)

# --------------------------------------------
# PROJECT - QUOTATION INTEGRATION
# --------------------------------------------

def get_project_or_404(db, project_id: int):
    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


def require_project_access(db, project: Project, user: AppUser) -> None:
    # Do not allow employees to attach quotations to arbitrary project IDs.
    if user.role in ('admin', 'super_admin'):
        return
    if project.project_manager_id == user.id:
        return
    membership = db.execute(
        select(ProjectMember.id).where(
            ProjectMember.project_id == project.id,
            ProjectMember.user_id == user.id,
        )
    ).first()
    if membership is None:
        raise HTTPException(status_code=403, detail="Not assigned to this project")


@router.get("/api/projects/{project_id}/quotations")
def list_project_quotations(
    project_id: int,
    user: AppUser = Depends(current_user),
):
    with Session() as db:
        project = get_project_or_404(db, project_id)
        require_project_access(db, project, user)

        query = (
            select(Inquiry)
            .where(Inquiry.project_id == project_id)
            .order_by(Inquiry.updated_at.desc())
        )

        if user.role not in ("admin", "super_admin"):
            query = query.where(
                Inquiry.created_by == user.clerk_user_id
            )

        records = db.execute(query).scalars().all()

        return [serialize_with_creator(db, item, user) for item in records]


@router.post(
    "/api/projects/{project_id}/quotations/{inquiry_id}"
)
def link_project_quotation(
    project_id: int,
    inquiry_id: str,
    user: AppUser = Depends(current_user),
):
    with Session.begin() as db:
        project = get_project_or_404(db, project_id)
        require_project_access(db, project, user)

        inquiry = authorized_inquiry(
            db,
            inquiry_id,
            user,
        )

        if (
            inquiry.project_id is not None
            and inquiry.project_id != project_id
        ):
            raise HTTPException(
                status_code=409,
                detail=(
                    "Quotation is already linked "
                    "to another project"
                ),
            )

        inquiry.project_id = project_id
        inquiry.updated_at = datetime.now(timezone.utc)

        return serialize(inquiry)


@router.delete(
    "/api/projects/{project_id}/quotations/{inquiry_id}"
)
def unlink_project_quotation(
    project_id: int,
    inquiry_id: str,
    user: AppUser = Depends(current_user),
):
    with Session.begin() as db:
        project = get_project_or_404(db, project_id)
        require_project_access(db, project, user)

        inquiry = authorized_inquiry(
            db,
            inquiry_id,
            user,
        )

        if inquiry.project_id != project_id:
            raise HTTPException(
                status_code=404,
                detail="Quotation is not linked to this project",
            )

        inquiry.project_id = None
        inquiry.updated_at = datetime.now(timezone.utc)

        return serialize(inquiry)


@router.get('/api/inquiries/{inquiry_id}')
def read_inquiry(inquiry_id: str, user: AppUser = Depends(current_user)):
    with Session() as db:
        return serialize(authorized_inquiry(db, inquiry_id, user))

@router.put('/api/inquiries/{inquiry_id}')
def update_inquiry(inquiry_id: str, payload: InquiryPayload,
                   user: AppUser = Depends(current_user)):
    validate(payload)
    with Session.begin() as db:
        inquiry = authorized_inquiry(db, inquiry_id, user)
        for key, value in payload.model_dump().items():
            setattr(inquiry, key, value)
        inquiry.updated_at = datetime.now(timezone.utc)
        return serialize(inquiry)

@router.delete('/api/inquiries/{inquiry_id}', status_code=204)
def delete_inquiry(inquiry_id: str, user: AppUser = Depends(current_user)):
    with Session.begin() as db:
        db.delete(authorized_inquiry(db, inquiry_id, user))
    (SIGNATURE_DIR / f'{inquiry_id}.png').unlink(missing_ok=True)
    return Response(status_code=204)

@router.post('/api/quote/preview')
def preview(payload: InquiryPayload, user: AppUser = Depends(current_user)):
    validate(payload)
    return calculate(payload.model_dump())

# PDF design is intentionally isolated from the API and pricing calculation logic.
# ReportLab canvas ensures each board occupies exactly one A4 page.
def format_inr(value):
    """Indian digit grouping with two decimal places, for PDF-safe Helvetica text."""
    amount = Decimal(str(value)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
    sign = '-' if amount < 0 else ''
    whole, fraction = f'{abs(amount):.2f}'.split('.')
    if len(whole) > 3:
        prefix, last_three = whole[:-3], whole[-3:]
        groups = []
        while prefix:
            groups.insert(0, prefix[-2:])
            prefix = prefix[:-2]
        whole = ','.join(groups + [last_three])
    return f'{sign}{whole}.{fraction}'

def _make_pdf(data, kind):
    out = io.BytesIO()
    c = canvas.Canvas(out, pagesize=A4)
    W, H = A4
    NAVY = colors.HexColor('#17263B')
    BLUE = colors.HexColor('#3469D6')
    SOFT = colors.HexColor('#F3F6FB')
    LINE = colors.HexColor('#DFE5EE')
    MUTED = colors.HexColor('#6B7890')
    WHITE = colors.white
    # Consistent A4 typography hierarchy.
    FONT_MAIN = 12       # Main section headings
    FONT_SUB = 10        # Subheadings and section labels
    FONT_BODY = 9        # Standard content and BOQ values
    FONT_FOOTER = 8    # Compact footer
    page = 0
    customer = data.get('customer') or {}
    floors = data.get('floors') or []
    project = str(customer.get('project') or customer.get('name') or 'Automation Project')
    reference = str(data.get('id') or 'DRAFT')[:8].upper()
    def clean(value):
        # Standard PDF fonts cannot render all Unicode; keep display safe.
        return str(value if value is not None else '').replace('₹','INR ').replace('\n',' ').strip()
    def t(x, y, value, size=10, bold=False, color=NAVY, right=False):
        c.setFillColor(color)
        c.setFont(PDF_FONT_BOLD if bold else PDF_FONT_REGULAR, size)
        value = clean(value)
        (c.drawRightString if right else c.drawString)(x, y, value)
    def wrapped(x, y, value, width, size=10, leading=14, color=NAVY, limit=6):
        lines = simpleSplit(clean(value), PDF_FONT_REGULAR, size, width)
        for line in lines[:limit]:
            t(x, y, line, size, color=color)
            y -= leading
        return y
    first_content_page_after_cover = False
    def begin(title, sub='', eyebrow='AUTOMATION CONFIGURATION', footer='CONFIGURATION BOOKLET'):
        nonlocal page, first_content_page_after_cover
        if page and not first_content_page_after_cover: c.showPage()
        first_content_page_after_cover = False
        page += 1
        # White brand strip with generous top breathing space, before the title band.
        # Do not draw a card or backing box around the transparent logo.
        c.setFillColor(WHITE)
        c.rect(0, H-60, W, 60, fill=1, stroke=0)
        if LOGO_FILE.is_file():
            try:
                with PILImage.open(LOGO_FILE) as logo:
                    logo = logo.convert('RGBA')
                    bounds = logo.getchannel('A').getbbox()
                    if bounds: logo = logo.crop(bounds)
                    iw, ih = logo.size
                    max_w, max_h = 185, 36
                    scale = min(max_w/max(iw, 1), max_h/max(ih, 1))
                    dw, dh = iw*scale, ih*scale
                    c.drawImage(ImageReader(logo), W-43-dw, H-17-dh,
                                width=dw, height=dh, mask='auto')
            except (OSError, ValueError):
                pass
        # No coloured navigation bar: keep the original coloured design elsewhere.
        # Leave this header area white beneath the coloured ANIPL logo.
        title_width = W - 84
        if eyebrow in ('BOARD CONFIGURATION', 'SENSOR CONFIGURATION', 'ACCESSORY CONFIGURATION'):
            t(42, H-73, eyebrow, FONT_MAIN, True, BLUE)
            # Keep location and product details at the standard subheading size.
            # Wrap long paths rather than shrinking the text below 10 pt.
            location = clean(sub)
            location_lines = simpleSplit(location, PDF_FONT_BOLD, FONT_SUB, title_width)
            for line_no, line in enumerate(location_lines[:3]):
                t(42, H-94-14*line_no, line, FONT_SUB, True, NAVY)
        else:
            if eyebrow:
                t(42, H-73, eyebrow, 7.8, True, BLUE)
            title_lines = simpleSplit(clean(title), PDF_FONT_BOLD, FONT_MAIN, title_width)
            for line_no, line in enumerate(title_lines[:2]):
                t(42, H-89-15*line_no, line, FONT_MAIN, True, NAVY)
            if sub and len(title_lines) < 2:
                wrapped(42, H-104, sub, title_width, 7.5, 9, NAVY, 1)
        # Reference-style ANIPL footer on every page.
        footer_top = 65
        c.setStrokeColor(colors.HexColor('#555555'))
        c.setLineWidth(0.75)
        c.line(42, footer_top, W-42, footer_top)
        center = W/2
        c.setFillColor(NAVY)
        c.setFont(PDF_FONT_BOLD, 8.0)
        c.drawCentredString(center, 51, 'ALPHANUMERIC INNOVATIONS PRIVATE LIMITED')
        c.setFont(PDF_FONT_REGULAR, 7.0)
        c.drawCentredString(center, 36, 'East Avenue, Ayyappa Society Rd, Madhapur, Hyderabad | www.alphanumericinnovations.com | sales@aniplgroup.com')
        t(42, 23, 'System Generated Quote', 7, color=MUTED)
        t(W-42, 16, f'Page {page}', 7, color=MUTED, right=True)
    def draw_cover_logo():
        """Draw an actual logo inset from the right edge, avoiding image clipping."""
        if not LOGO_FILE.is_file():
            return
        try:
            with PILImage.open(LOGO_FILE) as im:
                im = im.convert('RGBA')
                bbox = im.getchannel('A').getbbox()
                if bbox:
                    im = im.crop(bbox)
                iw, ih = im.size
                scale = min(168 / iw, 67 / ih)
                width, height = iw * scale, ih * scale
                c.drawImage(ImageReader(im), W - 65 - width, H - 40 - height,
                            width=width, height=height, mask='auto')
        except (OSError, ValueError):
            pass

    def draw_background(path):
        """Draw a background-only PNG, or keep a plain white page until supplied."""
        c.setFillColor(WHITE)
        c.rect(0, 0, W, H, fill=1, stroke=0)
        if path.is_file():
            try:
                c.drawImage(str(path), 0, 0, width=W, height=H,
                            preserveAspectRatio=False, mask='auto')
            except (OSError, ValueError):
                pass

    def cover_page():
        """Front cover: background art only; all branding and client text is dynamic."""
        nonlocal page
        page += 1
        draw_background(COVER_BG_FILE)
        draw_cover_logo()  # Exactly once, top right.

        # Place text in the blank upper portion, above the illustration.
        t(53, H-205, 'AUTOMATION PROJECT', 29, True, WHITE)
        t(53, H-240, 'Project Proposal & Quotation', 16, color=WHITE)

        t(53, H-288, 'PREPARED FOR', 14, True, WHITE)
        name = clean(customer.get('name') or 'Client')
        for i, line in enumerate(simpleSplit(name, PDF_FONT_BOLD, 22, W-106)[:2]):
            t(53, H-321-27*i, line, 22, True, WHITE)

        # One footer; the PNG must not contain any website/email text.
        #t(W-42, 53, 'www.aniplgroup.com', 12, right=True, color=WHITE)
        #t(W-42, 32, 'alphanumericinnovations@gmail.com', 11, right=True, color=WHITE)
        c.showPage()

    cover_page()
    # The cover consumes page 1; begin() should draw into the fresh page
    # already opened by cover_page(), not create another blank page.
    page = 1
    first_content_page_after_cover = True
    def label_value(label,value,x,y,width=210):
        t(x,y,clean(label).upper(),8,True,MUTED)
        return wrapped(x,y-18, clean(value) or 'Not provided',width,10,14,NAVY,3)-12
    def section(text,y,underline=True):
        t(43,y,text,FONT_MAIN,True)
        if underline:
            c.setStrokeColor(BLUE); c.setLineWidth(1.3);c.line(43,y-9,W-43,y-9)
        return y-33
    def row(label,value,y,height=34):
        c.setFillColor(SOFT if int((H-y)/height)%2==0 else WHITE)
        c.roundRect(43,y-height+4,W-86,height,4,fill=1,stroke=0)
        t(56,y-14,label,FONT_BODY,True)
        wrapped(214,y-14,value,W-274,FONT_BODY,12,limit=2)
        return y-height
    def count_boards(obj):
        return sum(max(1,int(b.get('quantity',1) or 1)) for r in obj.get('rooms',[]) for b in r.get('boards',[]) if b.get('product_id'))
    total_rooms=sum(sum(1 for r in f.get('rooms',[]) if not r.get('parent_room_id')) for f in floors)
    total_boards=sum(count_boards(f) for f in floors)
    if kind == 'quotation':
        pass
    else:
        begin('PROJECT & CLIENT INFORMATION',project,'PROJECT OVERVIEW')
        y=H-137
        y=section('01  Client and Project Details',y)
        for lab,key in [('Project Name','project'),('Client Name','name'),('Phone Number','phone'),('Email Address','email'),('Site Address','address'),('City','city'),('State','state'),('PIN Code','pincode'),('Quotation Number','quotation_number')]:
            val = customer.get(key)
            if key in ('project','name','phone','address','quotation_number') or val:
                y=row(lab,val or 'Not provided',y,32)
        y-=24
        y=section('02  Configuration Summary',y)
        for i,(title,value) in enumerate([('FLOORS',len(floors)),('ROOMS',total_rooms),('BOARDS',total_boards)]):
            x=43+i*173
            c.setFillColor(SOFT);c.roundRect(x,y-73,161,74,7,fill=1,stroke=0)
            t(x+13,y-24,str(value),24,True,BLUE)
            t(x+13,y-48,title,8,True,MUTED)
        y-=104
        y=section('Floor-wise Summary',y)
        for floor in floors:
            if y<87:
                begin('PROJECT SUMMARY (CONTINUED)',project)
                y=H-136
            y=row(clean(floor.get('name') or 'Floor'), f"{sum(1 for r in floor.get('rooms',[]) if not r.get('parent_room_id') or not any(p.get('id') == r.get('parent_room_id') for p in floor.get('rooms',[])))} rooms  |  {count_boards(floor)} boards",y,34)
        if not floors: t(45,y,'No floors configured yet',10,color=MUTED)
        # Each floor's visual layout precedes every board detail for that floor.
        serial = 0
        for floor in floors:
            floorname = clean(floor.get('name') or 'Floor')
            rooms = floor.get('rooms', [])
            floorcount = count_boards(floor)
            def overview_page(continued=False):
                begin('Layout Overview', floorname, 'PROJECT STRUCTURE')
                c.setFillColor(NAVY)
                c.roundRect(43,H-143,W-86,21,4,stroke=0,fill=1)
                t(55,H-136,floorname.upper(),8.5,True,WHITE)
                t(W-55,H-136,f'{sum(1 for r in rooms if not r.get("parent_room_id"))} Rooms  |  {floorcount} Boards',7.5,False,WHITE,True)
                return H-154
            # Group attached areas inside their parent room rather than rendering separate cards.
            parents = [r for r in rooms if not r.get('parent_room_id') or not any(p.get('id') == r.get('parent_room_id') for p in rooms)]
            def card_lines(room):
                lines = []
                def append_boards(area, prefix):
                    for board in area.get('boards', []):
                        if board.get('product_id'):
                            p = PRODUCT_MAP.get(board.get('product_id')) or {}
                            qty = max(1, int(board.get('quantity', 1) or 1))
                            # Display the actual module on each overview board row.
                            # For legacy 6&8M boards without a selected size, avoid guessing.
                            module = effective_module(p.get('modules', ''), board.get('module'))
                            product_name = clean(p.get('name', 'Board'))
                            label = f'{module} - {product_name}' if module else product_name
                            lines.append((prefix, label, qty))
                append_boards(room, '')
                for child in rooms:
                    if child.get('parent_room_id') == room.get('id'):
                        lines.append(('area', clean(child.get('name') or 'Attached Area'), 0))
                        append_boards(child, 'child')
                return lines
            def card_height(room):
                lines = card_lines(room)
                return 35 + sum(21 if kind == 'area' else 16 for kind, _, _ in lines) + (11 if not lines else 5)
            def room_card(room, x, top, width):
                lines = card_lines(room)
                height = card_height(room)
                c.setFillColor(WHITE); c.setStrokeColor(LINE)
                c.roundRect(x, top-height, width, height, 8, fill=1, stroke=1)
                total = sum(max(1, int(b.get('quantity', 1) or 1)) for area in [room] + [a for a in rooms if a.get('parent_room_id') == room.get('id')] for b in area.get('boards', []) if b.get('product_id'))
                name = clean(room.get('name') or 'Room')
                wrapped(x+12, top-17, name, width-85, 9, 10, NAVY, 1)
                t(x+width-10, top-17, f"{total} {'board' if total == 1 else 'boards'}", 7, True, BLUE, True)
                c.setStrokeColor(LINE); c.line(x+10, top-26, x+width-10, top-26)
                yy = top-32
                if not lines:
                    t(x+12, yy-8, 'No boards configured', 8, color=MUTED)
                for kind, label, qty in lines:
                    if kind == 'area':
                        c.setFillColor(SOFT); c.roundRect(x+8, yy-19, width-16, 19, 3, fill=1, stroke=0)
                        wrapped(x+14, yy-13, label, width-28, 8, 10, NAVY, 1)
                        yy -= 21
                    else:
                        offset = 17 if kind == 'child' else 11
                        suffix = f'  x{qty}' if qty > 1 else ''
                        wrapped(x+offset, yy-11, label+suffix, width-offset-11, 7.8, 9, NAVY if kind != 'child' else MUTED, 2)
                        yy -= 16
                return height
            # Compact two-column masonry layout: each card starts directly beneath
            # the preceding card in its own column. A tall card no longer creates
            # unused white space beneath the shorter card beside it.
            page_top = overview_page()
            column_x = [43, 57 + (W-100)/2]
            width = (W-100)/2
            column_y = [page_top, page_top]
            vertical_gap = 7
            safe_bottom = 76
            for parent_room in parents:
                height = card_height(parent_room)
                # Prefer the column with more available space, while preserving
                # input order and keeping each parent + its attached areas together.
                available = [i for i in (0, 1) if column_y[i] - height >= safe_bottom]
                if not available:
                    page_top = overview_page(True)
                    column_y = [page_top, page_top]
                    available = [0, 1]
                col = max(available, key=lambda i: (column_y[i], -i))
                room_card(parent_room, column_x[col], column_y[col], width)
                column_y[col] -= height + vertical_gap
            y = min(column_y)
            if not rooms: t(48,y-18,'No rooms have been added to this floor.',10,color=MUTED)
            for room in rooms:
                for board in room.get('boards',[]):
                    pid=board.get('product_id')
                    if not pid: continue
                    product=PRODUCT_MAP.get(pid) or {}
                    for unit in range(max(1,int(board.get('quantity',1) or 1))):
                        serial+=1
                        name=clean(product.get('name') or 'Unassigned Product')
                        # Fixed single-page board card; manufacturer image and design settings never split.
                        parent = next((r for r in rooms if r.get('id') == room.get('parent_room_id')), None)
                        room_path = (str(parent.get('name', 'Room')) + '  /  ' if parent else '') + str(room.get('name','Room'))
                        module = effective_module(product.get('modules', ''), board.get('module'))
                        product_label = f'{module} - {name}' if module else name
                        board_location = f'{floorname}  /  {room_path}  /  {board.get("label") or "Board "+str(serial)}  /  {product_label}'
                        begin('', board_location, 'BOARD CONFIGURATION')
                        # Transparent product artwork appears directly on the white page.
                        path=product_image_file(pid, board)
                        if path and path.is_file():
                            try:
                                reader=ImageReader(str(path));iw,ih=reader.getSize()
                                factor=min(450/iw,276/ih)
                                w,h=iw*factor,ih*factor
                                c.drawImage(reader,(W-w)/2,H-132-(276-h)/2-h,w,h,preserveAspectRatio=True,mask='auto')
                            except Exception:
                                t(58,H-265,'Product image could not be displayed',10,color=MUTED)
                        else: t(58,H-265,'Product image unavailable',10,color=MUTED)
                        # Compact, aligned specification and customization tables.
                        # Display source values without inventing missing specifications.
                        tech_top = H - 448
                        t(48, tech_top, 'TECHNICAL SPECIFICATIONS', FONT_SUB, True, BLUE)
                        c.setStrokeColor(LINE)
                        c.line(48, tech_top - 9, W - 48, tech_top - 9)
                        details = [x.strip() for x in (product.get('description') or '').split(';') if x.strip()]
                        if not details:
                            details = ['Technical specifications not available in the selected catalogue']
                        # Display only verified technical specifications in the PDF.
                        # Manufacturer SKUs remain available internally for image mapping.
                        spec_rows = details[:3]
                        spec_top = tech_top - 18
                        spec_h = 21
                        for i, value in enumerate(spec_rows):
                            top = spec_top - i*spec_h
                            if i % 2 == 0:
                                c.setFillColor(SOFT)
                                c.rect(48, top-spec_h, W-96, spec_h, fill=1, stroke=0)
                            wrapped(57, top-14, value, W-114, FONT_BODY, 11, NAVY, 1)
                            c.setStrokeColor(LINE)
                            c.setLineWidth(0.4)
                            c.line(48, top-spec_h, W-48, top-spec_h)
                        total_spec_rows = len(spec_rows)
                        c.setStrokeColor(LINE)
                        c.rect(48, spec_top-total_spec_rows*spec_h,
                               W-96, total_spec_rows*spec_h, fill=0, stroke=1)
                        customize_heading = H - 568
                        t(48, customize_heading, 'SELECTED CUSTOMIZATIONS', FONT_SUB, True, BLUE)
                        c.setStrokeColor(LINE)
                        c.line(48, customize_heading-9, W-48, customize_heading-9)
                        attrs = [('Panel finish', board.get('finish')),
                                 ('Button finish', board.get('button_finish')),
                                 ('Button style', board.get('button_style')),
                                 ('Reflector', board.get('reflector')),
                                 ('Button force', board.get('button_force')),
                                 ('Plug colour', board.get('plug_color'))]
                        left, mid, right = 48, W/2, W-48
                        top = customize_heading - 19
                        cell_h = 38
                        for i, (label, value) in enumerate(attrs):
                            col, line = i % 2, i // 2
                            xx = left if col == 0 else mid
                            yy = top-line*cell_h
                            if line % 2 == 0:
                                c.setFillColor(SOFT)
                                c.rect(xx, yy-cell_h, (mid-left if col == 0 else right-mid), cell_h, fill=1, stroke=0)
                            t(xx+9, yy-12, label.upper(), 7, True, MUTED)
                            wrapped(xx+9, yy-27, value or 'Not selected',
                                    (mid-left if col == 0 else right-mid)-20, 8.5, 11, NAVY, 1)
                        c.setStrokeColor(LINE)
                        c.setLineWidth(0.5)
                        c.rect(left, top-3*cell_h, right-left, 3*cell_h, fill=0, stroke=1)
                        c.line(mid, top, mid, top-3*cell_h)
                        for i in (1,2):
                            c.line(left, top-i*cell_h, right, top-i*cell_h)
    # Sensor pages follow the same full-page format as the board configuration pages.
    # The selected sensor is project-level; BOQ pricing is calculated separately.
    sensor_items = []
    for item in data.get('items', []):
        product = PRODUCT_MAP.get(item.get('product_id'))
        if product and product.get('category') in ('Sensor', 'Sensors'):
            sensor_items.append((product, item))
    if kind in ('configuration', 'combined'):
        for product, item in sensor_items:
            begin('', f"Project Sensors  /  {clean(product.get('name', 'Sensor'))}", 'SENSOR CONFIGURATION')
            # The image area intentionally has no grey background, like the board pages.
            path = product_image_file(product['id'])
            if path and path.is_file():
                try:
                    reader = ImageReader(str(path))
                    iw, ih = reader.getSize()
                    factor = min(450 / max(iw, 1), 276 / max(ih, 1))
                    dw, dh = iw * factor, ih * factor
                    c.drawImage(reader, (W-dw)/2, H-132-(276-dh)/2-dh,
                                width=dw, height=dh, preserveAspectRatio=True, mask='auto')
                except (OSError, ValueError):
                    t(58, H-265, 'Sensor image could not be displayed', 10, color=MUTED)
            else:
                t(58, H-265, 'Sensor image unavailable', 10, color=MUTED)

            # Show technical specifications only when verified details are present.
            # Suppress the former catalogue placeholder (model/specifications pending confirmation).
            details = [part.strip() for part in (product.get('description') or '').split(';')
                       if part.strip() and 'pending confirmation' not in part.lower()]
            if details:
                section_top = H - 448
                t(48, section_top, 'TECHNICAL SPECIFICATIONS', 10, True, BLUE)
                c.setStrokeColor(LINE)
                c.line(48, section_top - 9, W - 48, section_top - 9)
                spec_top = section_top - 18
                spec_h = 21
                for index, detail in enumerate(details[:3]):
                    top = spec_top - index * spec_h
                    if index % 2 == 0:
                        c.setFillColor(SOFT)
                        c.rect(48, top-spec_h, W-96, spec_h, fill=1, stroke=0)
                    wrapped(57, top-14, detail, W-114, FONT_BODY, 11, NAVY, 1)
                    c.setStrokeColor(LINE)
                    c.line(48, top-spec_h, W-48, top-spec_h)
                c.rect(48, spec_top-min(len(details),3)*spec_h,
                       W-96, min(len(details),3)*spec_h, fill=0, stroke=1)

    # Accessory configuration pages follow selected sensor pages.
    # One image per selected accessory, with the same clean image/specifications
    # format as switchboards and sensors; line items and prices remain unchanged.
    if kind in ('configuration', 'combined'):
        for item in data.get('items', []):
            product = PRODUCT_MAP.get(item.get('product_id'))
            if not product or product.get('category') != 'Accessory':
                continue
            name = clean(product.get('name', 'Accessory'))
            begin('', f"Project Accessories  /  {name}", 'ACCESSORY CONFIGURATION')
            path = product_image_file(product['id'])
            if path and path.is_file():
                try:
                    reader = ImageReader(str(path))
                    iw, ih = reader.getSize()
                    factor = min(450 / max(iw, 1), 276 / max(ih, 1))
                    dw, dh = iw * factor, ih * factor
                    c.drawImage(reader, (W-dw)/2, H-132-(276-dh)/2-dh,
                                width=dw, height=dh, preserveAspectRatio=True, mask='auto')
                except (OSError, ValueError):
                    t(58, H-265, 'Accessory image could not be displayed', 10, color=MUTED)
            else:
                t(58, H-265, 'Accessory image unavailable', 10, color=MUTED)

            spec_heading = H - 448
            t(48, spec_heading, 'TECHNICAL SPECIFICATIONS', FONT_SUB, True, BLUE)
            c.setStrokeColor(LINE)
            c.line(48, spec_heading-9, W-48, spec_heading-9)
            details = [part.strip() for part in accessory_description(product).split(';') if part.strip()]
            if not details:
                details = ['Technical specifications not stated in supplied catalogue']
            spec_top = spec_heading-18
            spec_h = 30
            for index, detail in enumerate(details[:8]):
                yy = spec_top-index*spec_h
                if index % 2 == 0:
                    c.setFillColor(SOFT)
                    c.rect(48, yy-spec_h, W-96, spec_h, fill=1, stroke=0)
                wrapped(57, yy-13, detail, W-114, FONT_BODY, 11, NAVY, 2)
                c.setStrokeColor(LINE)
                c.line(48, yy-spec_h, W-48, yy-spec_h)
            c.rect(48, spec_top-min(len(details),8)*spec_h,
                   W-96, min(len(details),8)*spec_h, fill=0, stroke=1)

    if kind in ('quotation','combined'):
        calc=calculate(data)
        lines=calc['boq_lines']
        # Consistent table geometry on every quotation page.
        left, right = 43, W - 43
        columns = [left, 72, 309, 354, 462, right]
        table_line = colors.HexColor('#C7D0DE')
        row_height = 46
        def grid_vertical(top, bottom):
            c.setStrokeColor(table_line)
            c.setLineWidth(0.65)
            for xx in columns:
                c.line(xx, top, xx, bottom)
        def quote_page(continued=False):
            begin('PRODUCTS BOQ',
                  f'{project}  |  Reference {reference}', '', 'PRODUCTS BOQ')
            top, bottom = H-136, H-165
            c.setFillColor(NAVY)
            c.rect(left, bottom, right-left, top-bottom, stroke=0, fill=1)
            headings = [('S.NO', 48), ('PRODUCT', 82), ('QTY', 319),
                        ('PRICE', 364), ('AMOUNT', 472)]
            for heading, xx in headings:
                t(xx, H-154, heading, FONT_BODY, True, WHITE)
            c.setStrokeColor(table_line)
            c.setLineWidth(0.65)
            c.rect(left, bottom, right-left, top-bottom, stroke=1, fill=0)
            for xx in columns[1:-1]:
                c.line(xx, top, xx, bottom)
            return bottom
        y = quote_page()
        for i, line in enumerate(lines):
            if y-row_height < 155:
                y = quote_page(True)
            row_bottom = y-row_height
            c.setFillColor(SOFT if i % 2 == 0 else WHITE)
            c.rect(left, row_bottom, right-left, row_height, stroke=0, fill=1)
            name = clean(f"{line['modules']} - {line['name']}" if line.get('modules') else line['name'])
            desc = ''
            t(53, y-22, str(i + 1), FONT_BODY)
            wrapped(82, y-15, name, 220, FONT_BODY, 11, NAVY, limit=1)
            wrapped(82, y-30, desc, 220, 7.2, 9, MUTED, limit=1)
            t(320, y-22, str(line['quantity']), FONT_BODY)
            t(361, y-22, format_inr(line['unit_price']), FONT_BODY)
            t(right-7, y-22, format_inr(line['total']), FONT_BODY, True, right=True)
            grid_vertical(y, row_bottom)
            c.setStrokeColor(table_line)
            c.line(left, row_bottom, right, row_bottom)
            y = row_bottom
        # Display the backend-calculated values directly. Product-specific discounts
        # are already included in subtotal, and the overall discount is applied once.
        values = [('Subtotal', calc['subtotal'])]
        if calc['discount_amount'] > 0:
            values.append(('Discount', -calc['discount_amount']))
        if calc['gst_enabled']:
            values.append(('GST (18%)', calc['tax_amount']))
        if calc['shipping'] > 0:
            values.append(('Shipping / forwarding', calc['shipping']))
        values.append(('TOTAL AMOUNT', calc['total']))
        total_row_h = 27
        if y - len(values)*total_row_h < 95:
            y = quote_page(True)
        amount_separator = columns[-2]
        for label, amount in values:
            major = label == 'TOTAL AMOUNT'
            bottom = y-total_row_h
            c.setFillColor(NAVY if major else WHITE)
            c.rect(left, bottom, right-left, total_row_h, fill=1, stroke=0)
            c.setStrokeColor(table_line)
            c.setLineWidth(0.65)
            # One outer border, one internal divider, and horizontal row borders.
            c.line(left, y, right, y)
            c.line(left, bottom, right, bottom)
            c.line(left, y, left, bottom)
            c.line(amount_separator, y, amount_separator, bottom)
            c.line(right, y, right, bottom)
            t(amount_separator-9, bottom+9, label, FONT_BODY, major,
              WHITE if major else NAVY, right=True)
            t(right-8, bottom+9, format_inr(amount), FONT_BODY, major,
              WHITE if major else NAVY, right=True)
            y = bottom
        y -= 16
        if data.get('terms',{}).get('notes') and y>100:
            wrapped(45,y-6,'Commercial notes: '+str(data['terms']['notes']),W-90,8,11,limit=3)
    # Terms, thank-you note, signature and bank details flow continuously.
    if kind in ('quotation', 'combined'):
        quote_terms = data.get('terms') or {}
        selected = quote_terms.get('selected_terms', [term['id'] for term in STANDARD_TERMS if term['id'] != 'amc'])
        if not isinstance(selected, list): selected = []
        chosen = [term['text'] for term in STANDARD_TERMS if term['id'] in selected]
        for text_value in (quote_terms.get('custom_terms') or [])[:20]:
            if isinstance(text_value, str) and text_value.strip():
                chosen.append(text_value.strip()[:1500])
        if chosen:
            begin('TERMS & CONDITIONS', '', '', 'TERMS & CONDITIONS')
            y = H-140
        else:
            # Continue from quotation when no clauses are selected; create a new page
            # only if the existing page cannot contain the acceptance content.
            if y < 330:
                begin('TERMS & CONDITIONS', '', '', 'TERMS & CONDITIONS')
                y = H-140
            else:
                y -= 22
        for index, clause in enumerate(chosen, 1):
            lines = simpleSplit(clean(f'{index}. {clause}'), PDF_FONT_REGULAR, 9, W-94)
            if y - len(lines)*13 - 14 < 90:
                begin('TERMS & CONDITIONS', '', '', 'TERMS & CONDITIONS')
                y = H-140
            for line in lines:
                t(47, y, line, 9)
                y -= 13
            y -= 12
        closing = 'We thank you for considering our proposal and look forward to your valued order.'
        bank = quote_terms.get('bank_details') or DEFAULT_BANK
        if not isinstance(bank, dict): bank = DEFAULT_BANK
        bank_rows = [('Account Name','account_name'), ('Account Number','account_number'),
                     ('IFSC Code','ifsc'), ('Branch','branch')]
        # Keep acknowledgement, signature and bank details together when possible.
        bank_required_height = 415
        if y < bank_required_height:
            begin('', '', '', 'CLOSING DETAILS')
            y = H-140
        y = wrapped(47, y, closing, W-94, 10, 15, limit=3)-29
        t(47, y, 'For ALPHANUMERIC INNOVATIONS PRIVATE LIMITED', 10, True)
        y -= 14
        signature_path = SIGNATURE_DIR / f"{data.get('id', '')}.png"
        # Use the inquiry's uploaded signature; otherwise use the company default.
        if not signature_path.is_file():
            signature_path = LOGO_FILE.parent / 'default_signature.png'
        if signature_path.is_file():
            try:
                with PILImage.open(signature_path) as img:
                    sw, sh = img.size
                max_w, max_h = 175, 65
                scale = min(max_w/max(sw,1), max_h/max(sh,1))
                iw, ih = sw*scale, sh*scale
                c.drawImage(str(signature_path), 47, y-ih-13, width=iw, height=ih,
                            preserveAspectRatio=True, mask='auto')
            except (OSError, ValueError):
                pass
        y -= 69
        c.setStrokeColor(NAVY);
        t(47, y-16, 'Authorized Signatory', 9, True)
        y -= 48
        # Reserve space for the heading, four 36-pt bank rows, and footer.
        # Never draw the bank table into the footer area (footer begins at y=65).
        bank_table_height = len(bank_rows) * 36
        bank_heading_height = 33
        bank_safe_bottom = 85
        if y - bank_heading_height - bank_table_height < bank_safe_bottom:
            begin('BANK DETAILS', '', '', 'BANK DETAILS')
            y = H - 140
        y = section('BANK DETAILS', y, underline=False)
        # Invoice-style two-column table with both outer and inner grid lines.
        x0, x1, x2 = 43, 207, W-43
        row_height = 36
        c.setStrokeColor(NAVY)
        c.setLineWidth(0.7)
        for i, (label, key) in enumerate(bank_rows):
            top = y - i*row_height
            bottom = top - row_height
            if i % 2 == 0:
                c.setFillColor(SOFT)
                c.rect(x0, bottom, x2-x0, row_height, fill=1, stroke=0)
            c.setStrokeColor(LINE)
            c.line(x0, bottom, x2, bottom)
            t(x0+10, top-22, label, 9, True)
            value = str(bank.get(key, DEFAULT_BANK[key]))[:100]
            wrapped(x1+10, top-22, value, x2-x1-18, 9, 11, limit=2)
        table_bottom = y - len(bank_rows)*row_height
        c.setStrokeColor(NAVY)
        c.setLineWidth(0.7)
        c.rect(x0, table_bottom, x2-x0, len(bank_rows)*row_height, fill=0, stroke=1)
        c.line(x1, y, x1, table_bottom)
        y = table_bottom
    # Closing cover: independent of the normal quotation page header/footer.
    c.showPage()
    draw_background(CLOSING_BG_FILE)
    draw_cover_logo()  # Top-right logo.

    # Closing-page contact information, legible against the dark artwork.
    t(W-42, 53, 'www.alphanumericinnovations.com', 12, right=True, color=WHITE)
    t(W-42, 32, 'sales@aniplgroup.com', 11, right=True, color=WHITE)
    c.save()
    return out.getvalue()

def configuration_booklet(data):
    return _make_pdf(data,'configuration')

def pdf_export(inquiry_id: str, kind: str, user: AppUser):
    with Session() as db:
        data=serialize(authorized_inquiry(db,inquiry_id,user))
    if kind not in ('configuration','quotation','combined'):
        raise HTTPException(400,'Unsupported PDF type')
    result=_make_pdf(data,kind)
    return Response(content=result,media_type='application/pdf',headers={
        'Content-Disposition':f'attachment; filename="{kind}-{inquiry_id[:8]}.pdf"'})
@router.get('/api/inquiries/{inquiry_id}/configuration.pdf')
def configuration_pdf(inquiry_id:str, user: AppUser = Depends(current_user)):
    return pdf_export(inquiry_id,'configuration',user)
@router.get('/api/inquiries/{inquiry_id}/quotation.pdf')
def quotation_pdf(inquiry_id:str, user: AppUser = Depends(current_user)):
    return pdf_export(inquiry_id,'quotation',user)

@router.get('/api/inquiries/{inquiry_id}/combined.pdf')
def combined_pdf(inquiry_id:str, user: AppUser = Depends(current_user)):
    return pdf_export(inquiry_id,'combined',user)
