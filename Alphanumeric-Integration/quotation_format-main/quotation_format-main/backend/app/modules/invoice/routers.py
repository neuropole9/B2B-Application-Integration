from datetime import date, timedelta
from decimal import Decimal
from io import BytesIO
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse, StreamingResponse
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload
from app.db.session import get_db
from app.core.security import CurrentUser
from app.modules.users.models import User
from .models import Product, Invoice, InvoiceItem, Company
from .schemas import ProductCreate, InvoiceCreate, InvoiceOut, CompanyDefaults
from .calculations import calculate_invoice, amount_to_words
from .pdf import build_invoice_pdf
from .signature import (
    DEFAULT_SIGNATURE_PATH,
    decode_signature_data_url,
    remove_signature_image,
    save_signature_image,
    signature_storage_path,
)

def require_invoice_access(
    clerk_user_id: CurrentUser,
    db: Session = Depends(get_db),
) -> None:
    user = db.execute(
        select(User).where(User.clerk_user_id == clerk_user_id)
    ).scalar_one_or_none()
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=403,
            detail="Invoice access is not enabled for this account",
        )


router = APIRouter(dependencies=[Depends(require_invoice_access)])

_COMPANY_SNAPSHOT_FIELDS = {
    "company_name": "name",
    "company_address": "address",
    "company_gstin": "gstin",
    "company_state": "state",
    "company_state_code": "state_code",
    "company_phone": "phone",
    "company_email": "email",
    "bank_account_holder": "account_holder",
    "bank_name": "bank_name",
    "bank_account_number": "account_number",
    "bank_branch": "branch",
    "bank_ifsc": "ifsc",
}
_BILLING_TO_SHIPPING_FIELDS = {
    "customer_name": "consignee_name",
    "customer_address": "consignee_address",
    "customer_gstin": "consignee_gstin",
    "customer_state": "consignee_state",
    "customer_state_code": "consignee_state_code",
    "customer_phone": "consignee_phone",
    "customer_email": "consignee_email",
}


def _invoice_values(payload: InvoiceCreate, company: Company) -> dict:
    values = payload.model_dump(exclude={"items", "signature_image"})
    for invoice_field, company_field in _COMPANY_SNAPSHOT_FIELDS.items():
        if values[invoice_field] is None:
            values[invoice_field] = getattr(company, company_field)
    if values["same_as_billing"]:
        for billing_field, shipping_field in _BILLING_TO_SHIPPING_FIELDS.items():
            values[shipping_field] = values[billing_field]
    return values


def _supplier_state_code(values: dict, company: Company):
    state_code = values["company_state_code"]
    return company.state_code if state_code is None else state_code


def _validated_signature_upload(signature_image: str | None):
    if signature_image is None or signature_image == "default":
        return None
    try:
        return decode_signature_data_url(signature_image)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error


@router.get("/signature/default")
def default_invoice_signature():
    return FileResponse(
        DEFAULT_SIGNATURE_PATH,
        media_type="image/png",
    )


@router.get("/health")
def health(clerk_user_id: CurrentUser):
    return {"status": "ok"}

@router.get("/company", response_model=CompanyDefaults)
def company_defaults(db: Session = Depends(get_db)):
    company = db.query(Company).first()
    if not company:
        raise HTTPException(400, "Company not configured")
    return {
        "name": company.name,
        "address": company.address,
        "gstin": company.gstin,
        "state": company.state,
        "state_code": company.state_code,
        "phone": company.phone,
        "email": company.email,
        "account_holder": company.account_holder,
        "bank_name": company.bank_name,
        "account_number": company.account_number,
        "branch": company.branch,
        "ifsc": company.ifsc,
    }

@router.get("/products")
def products(search: str = "", db: Session = Depends(get_db), clerk_user_id: CurrentUser = None):
    query = db.query(Product).filter(or_(Product.owner_clerk_id == clerk_user_id, Product.owner_clerk_id.is_(None)))
    if search:
        term = f"%{search}%"
        query = query.filter(or_(Product.name.ilike(term), Product.sku.ilike(term), Product.description.ilike(term)))
    return query.order_by(Product.id).all()

@router.get("/products/{product_id}")
def product(product_id: int, db: Session = Depends(get_db), clerk_user_id: CurrentUser = None):
    item = db.get(Product, product_id)
    if item and item.owner_clerk_id not in (None, clerk_user_id):
        raise HTTPException(404, "Product not found")
    if not item: raise HTTPException(404, "Product not found")
    return item

@router.post("/products", status_code=201)
def create_product(payload: ProductCreate, db: Session = Depends(get_db), clerk_user_id: CurrentUser = None):
    if payload.sku:
        if db.query(Product).filter(Product.sku == payload.sku).first():
            raise HTTPException(409, "SKU already exists")
    item = Product(**payload.model_dump(), owner_clerk_id=clerk_user_id)
    db.add(item); db.commit(); db.refresh(item)
    return item

@router.put("/products/{product_id}")
def update_product(product_id: int, payload: ProductCreate, db: Session = Depends(get_db), clerk_user_id: CurrentUser = None):
    item = db.get(Product, product_id)
    if not item: raise HTTPException(404, "Product not found")
    if item.owner_clerk_id not in (None, clerk_user_id):
        raise HTTPException(404, "Product not found")
    for key, value in payload.model_dump().items(): setattr(item, key, value)
    db.commit(); db.refresh(item)
    return item

@router.delete("/products/{product_id}", status_code=204)
def delete_product(product_id: int, db: Session = Depends(get_db), clerk_user_id: CurrentUser = None):
    item = db.get(Product, product_id)
    if not item: raise HTTPException(404, "Product not found")
    if item.owner_clerk_id not in (None, clerk_user_id):
        raise HTTPException(404, "Product not found")
    db.delete(item); db.commit()

def next_invoice_number(db):
    count = db.query(Invoice).count()
    return f"INV-{date.today().strftime('%Y')}-{count + 1:04d}"

@router.get("/invoices")
def invoices(search: str = "", status: str = "", payment_status: str = "",
             from_date: str = "", to_date: str = "", db: Session = Depends(get_db), clerk_user_id: CurrentUser = None):
    query = db.query(Invoice).filter(Invoice.owner_clerk_id == clerk_user_id)
    if search:
        term = f"%{search}%"
        query = query.filter(or_(Invoice.invoice_number.ilike(term), Invoice.customer_name.ilike(term)))
    if status: query = query.filter(Invoice.status == status)
    if payment_status: query = query.filter(Invoice.payment_status == payment_status)
    if from_date: query = query.filter(Invoice.invoice_date >= date.fromisoformat(from_date))
    if to_date: query = query.filter(Invoice.invoice_date <= date.fromisoformat(to_date))
    return query.order_by(Invoice.created_at.desc()).all()

@router.get("/invoices/{invoice_id}", response_model=InvoiceOut)
def invoice(invoice_id: int, db: Session = Depends(get_db), clerk_user_id: CurrentUser = None):
    item = db.execute(
        select(Invoice)
        .options(selectinload(Invoice.items))
        .where(Invoice.id == invoice_id)
    ).scalar_one_or_none()
    if not item: raise HTTPException(404, "Invoice not found")
    if item.owner_clerk_id != clerk_user_id: raise HTTPException(404, "Invoice not found")
    return item

@router.get("/invoices/{invoice_id}/signature")
def invoice_signature(invoice_id: int, db: Session = Depends(get_db), clerk_user_id: CurrentUser = None):
    item = db.get(Invoice, invoice_id)
    if not item or item.owner_clerk_id != clerk_user_id:
        raise HTTPException(404, "Invoice not found")
    if not item.signature_path or item.signature_path == "default":
        raise HTTPException(404, "Custom invoice signature not found")
    path = signature_storage_path(item.signature_path)
    if path is None or not path.is_file():
        raise HTTPException(404, "Custom invoice signature not found")
    media_type = "image/jpeg" if path.suffix == ".jpeg" else "image/png"
    return FileResponse(path, media_type=media_type)

@router.post("/invoices", status_code=201)
def create_invoice(payload: InvoiceCreate, db: Session = Depends(get_db), clerk_user_id: CurrentUser = None):
    company = db.query(Company).first()
    if not company: raise HTTPException(400, "Company not configured")
    if payload.due_date < payload.invoice_date:
        raise HTTPException(422, "Due date cannot be before invoice date")
    signature_upload = _validated_signature_upload(payload.signature_image)
    values = _invoice_values(payload, company)
    raw_items = [item.model_dump() for item in payload.items]
    result = calculate_invoice(
        raw_items,
        _supplier_state_code(values, company),
        payload.place_state_code,
    )
    inv = Invoice(**values,
                  owner_clerk_id=clerk_user_id,
                  invoice_number=next_invoice_number(db),
                  company_id=company.id,
                  signature_path="default",
                  subtotal=result["subtotal"], cgst=result["cgst"], sgst=result["sgst"],
                  igst=result["igst"], total_gst=result["total_gst"],
                  round_off=result["round_off"], grand_total=result["grand_total"])
    db.add(inv); db.flush()
    if signature_upload:
        inv.signature_path = save_signature_image(*signature_upload)
    for index, item in enumerate(result["items"]):
        db.add(InvoiceItem(invoice_id=inv.id, product_id=item.get("product_id"),
            description=item["description"], hsn_sac=item["hsn_sac"], unit=item["unit"],
            quantity=item["quantity"], unit_price=item["unit_price"], discount=item["discount"],
            gst_rate=item["gst_rate"], line_total=item["line_total"], taxable=item["taxable"],
            cgst=item["cgst"], sgst=item["sgst"], igst=item["igst"]))
    db.commit(); db.refresh(inv)
    return inv

@router.post("/invoices/pdf-preview")
def preview_invoice_pdf(payload: InvoiceCreate, db: Session = Depends(get_db)):
    company = db.query(Company).first()
    if not company: raise HTTPException(400, "Company not configured")
    if payload.due_date < payload.invoice_date:
        raise HTTPException(422, "Due date cannot be before invoice date")
    _validated_signature_upload(payload.signature_image)
    values = _invoice_values(payload, company)
    result = calculate_invoice(
        [item.model_dump() for item in payload.items],
        _supplier_state_code(values, company),
        payload.place_state_code,
    )
    invoice_number = next_invoice_number(db)
    invoice = Invoice(
        **values,
        invoice_number=invoice_number,
        company_id=company.id,
        subtotal=result["subtotal"],
        cgst=result["cgst"],
        sgst=result["sgst"],
        igst=result["igst"],
        total_gst=result["total_gst"],
        round_off=result["round_off"],
        grand_total=result["grand_total"],
    )
    invoice.company = company
    invoice.items = [
        InvoiceItem(
            product_id=item.get("product_id"),
            description=item["description"],
            hsn_sac=item["hsn_sac"],
            unit=item["unit"],
            quantity=item["quantity"],
            unit_price=item["unit_price"],
            discount=item["discount"],
            gst_rate=item["gst_rate"],
            line_total=item["line_total"],
            taxable=item["taxable"],
            cgst=item["cgst"],
            sgst=item["sgst"],
            igst=item["igst"],
        )
        for item in result["items"]
    ]
    pdf = build_invoice_pdf(
        invoice,
        signature_image=payload.signature_image,
    )
    return StreamingResponse(
        BytesIO(pdf),
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{invoice_number}.pdf"'
        },
    )

@router.put("/invoices/{invoice_id}")
def update_invoice(invoice_id: int, payload: InvoiceCreate, db: Session = Depends(get_db), clerk_user_id: CurrentUser = None):
    inv = db.get(Invoice, invoice_id)
    if not inv: raise HTTPException(404, "Invoice not found")
    if inv.owner_clerk_id != clerk_user_id: raise HTTPException(404, "Invoice not found")
    company = db.query(Company).first()
    if not company: raise HTTPException(400, "Company not configured")
    signature_upload = _validated_signature_upload(payload.signature_image)
    previous_signature_path = inv.signature_path
    values = _invoice_values(payload, company)
    result = calculate_invoice(
        [i.model_dump() for i in payload.items],
        _supplier_state_code(values, company),
        payload.place_state_code,
    )
    for key, value in values.items(): setattr(inv, key, value)
    signature_changed = False
    if payload.signature_image == "default":
        inv.signature_path = "default"
        signature_changed = previous_signature_path != "default"
    elif signature_upload:
        inv.signature_path = save_signature_image(*signature_upload)
        signature_changed = True
    inv.subtotal=result["subtotal"]; inv.cgst=result["cgst"]; inv.sgst=result["sgst"]
    inv.igst=result["igst"]; inv.total_gst=result["total_gst"]
    inv.round_off=result["round_off"]; inv.grand_total=result["grand_total"]
    inv.items.clear()
    db.flush()
    for item in result["items"]:
        inv.items.append(InvoiceItem(product_id=item.get("product_id"), description=item["description"],
            hsn_sac=item["hsn_sac"], unit=item["unit"], quantity=item["quantity"],
            unit_price=item["unit_price"], discount=item["discount"], gst_rate=item["gst_rate"],
            line_total=item["line_total"], taxable=item["taxable"], cgst=item["cgst"],
            sgst=item["sgst"], igst=item["igst"]))
    db.commit(); db.refresh(inv)
    if signature_changed:
        remove_signature_image(previous_signature_path)
    return inv

@router.delete("/invoices/{invoice_id}", status_code=204)
def delete_invoice(invoice_id: int, db: Session = Depends(get_db), clerk_user_id: CurrentUser = None):
    inv = db.get(Invoice, invoice_id)
    if not inv: raise HTTPException(404, "Invoice not found")
    if inv.owner_clerk_id != clerk_user_id: raise HTTPException(404, "Invoice not found")
    signature_path = inv.signature_path
    db.delete(inv); db.commit()
    remove_signature_image(signature_path)

@router.patch("/invoices/{invoice_id}/status")
def status_invoice(invoice_id: int, payment_status: str = Query(...), db: Session = Depends(get_db), clerk_user_id: CurrentUser = None):
    inv = db.get(Invoice, invoice_id)
    if not inv: raise HTTPException(404, "Invoice not found")
    if inv.owner_clerk_id != clerk_user_id: raise HTTPException(404, "Invoice not found")
    if payment_status not in {"paid", "unpaid", "draft"}:
        raise HTTPException(422, "Invalid payment status")
    inv.payment_status = payment_status
    db.commit(); db.refresh(inv)
    return inv

@router.post("/invoices/{invoice_id}/duplicate")
def duplicate_invoice(invoice_id: int, db: Session = Depends(get_db), clerk_user_id: CurrentUser = None):
    source = db.get(Invoice, invoice_id)
    if not source: raise HTTPException(404, "Invoice not found")
    if source.owner_clerk_id != clerk_user_id: raise HTTPException(404, "Invoice not found")
    duplicated_signature_path = source.signature_path
    if source.signature_path and source.signature_path != "default":
        source_signature_file = signature_storage_path(source.signature_path)
        if source_signature_file is None or not source_signature_file.is_file():
            raise HTTPException(404, "Custom invoice signature not found")
        duplicated_signature_path = save_signature_image(
            source_signature_file.read_bytes(),
            source_signature_file.suffix.removeprefix("."),
        )
    duplicate = Invoice(
        owner_clerk_id=clerk_user_id,
        invoice_number=next_invoice_number(db), invoice_date=date.today(),
        due_date=date.today() + timedelta(days=7), place_of_supply=source.place_of_supply,
        place_state_code=source.place_state_code, payment_terms=source.payment_terms,
        delivery_note=source.delivery_note, reference_no=source.reference_no,
        reference_date=source.reference_date, other_references=source.other_references,
        buyers_order_no=source.buyers_order_no, buyers_order_date=source.buyers_order_date,
        dispatch_document_no=source.dispatch_document_no,
        delivery_note_date=source.delivery_note_date,
        dispatched_through=source.dispatched_through,
        destination=source.destination, terms_of_delivery=source.terms_of_delivery,
        payment_status="unpaid", status="draft", notes=source.notes,
        company_id=source.company_id, customer_id=source.customer_id,
        customer_name=source.customer_name, customer_address=source.customer_address,
        customer_phone=source.customer_phone, customer_email=source.customer_email,
        customer_gstin=source.customer_gstin, customer_state=source.customer_state,
        customer_state_code=source.customer_state_code,
        company_name=source.company_name, company_address=source.company_address,
        company_gstin=source.company_gstin, company_state=source.company_state,
        company_state_code=source.company_state_code, company_phone=source.company_phone,
        company_email=source.company_email, consignee_name=source.consignee_name,
        consignee_address=source.consignee_address, consignee_gstin=source.consignee_gstin,
        consignee_state=source.consignee_state, consignee_state_code=source.consignee_state_code,
        consignee_phone=source.consignee_phone, consignee_email=source.consignee_email,
        same_as_billing=source.same_as_billing,
        bank_account_holder=source.bank_account_holder, bank_name=source.bank_name,
        bank_account_number=source.bank_account_number, bank_branch=source.bank_branch,
        bank_ifsc=source.bank_ifsc,
        declarations=(
            [dict(item) for item in source.declarations]
            if source.declarations is not None
            else None
        ),
        signature_path=duplicated_signature_path,
        subtotal=source.subtotal,
        cgst=source.cgst, sgst=source.sgst, igst=source.igst, total_gst=source.total_gst,
        round_off=source.round_off, grand_total=source.grand_total)
    db.add(duplicate); db.flush()
    for item in source.items:
        db.add(InvoiceItem(invoice_id=duplicate.id, product_id=item.product_id,
            description=item.description, hsn_sac=item.hsn_sac, unit=item.unit,
            quantity=item.quantity, unit_price=item.unit_price, discount=item.discount,
            gst_rate=item.gst_rate, line_total=item.line_total, taxable=item.taxable,
            cgst=item.cgst, sgst=item.sgst, igst=item.igst))
    db.commit(); db.refresh(duplicate)
    return duplicate

@router.get("/invoices/{invoice_id}/pdf")
def invoice_pdf(invoice_id: int, db: Session = Depends(get_db), clerk_user_id: CurrentUser = None):
    inv = db.get(Invoice, invoice_id)
    if not inv: raise HTTPException(404, "Invoice not found")
    if inv.owner_clerk_id != clerk_user_id: raise HTTPException(404, "Invoice not found")
    pdf = build_invoice_pdf(inv)
    return StreamingResponse(BytesIO(pdf), media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{inv.invoice_number}.pdf"'})

@router.get("/dashboard/stats")
def dashboard(db: Session = Depends(get_db), clerk_user_id: CurrentUser = None):
    invoices = db.query(Invoice).filter(Invoice.owner_clerk_id == clerk_user_id).all()
    total_value = sum(Decimal(str(i.grand_total or 0)) for i in invoices)
    recent = sorted(invoices, key=lambda i: i.created_at or date.today(), reverse=True)[:5]
    return {"total_invoices": len(invoices), "total_value": float(total_value),
            "paid_invoices": sum(i.payment_status == "paid" for i in invoices),
            "unpaid_invoices": sum(i.payment_status != "paid" for i in invoices),
            "recent_invoices": recent}
