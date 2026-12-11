from io import BytesIO
from decimal import Decimal
from datetime import datetime
from html import escape, unescape
import re
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Image, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy import select
from sqlalchemy.orm import Session
from .config import settings
from . import models as m
from .reports_TableFormat import _media_path, _page_frame, _wide_table
from .reports import (
    FONT_BOLD,
    FONT_REGULAR,
    PAGE_MARGIN_X,
    _draw_logo as _book_draw_logo,
    _spec_key,
    _visible_spec_map,
)
from .pdf_format import compact_decimal, indian_number, inr, percent


def rupee(v):
    return inr(v)


def quotation_price(v):
    return f"₹ {indian_number(v)}"


def quotation_price_html(value) -> str:
    return safe(quotation_price(value)).replace(" ", "&nbsp;")


def safe(value) -> str:
    return escape(str(value or ""))


def format_address(*parts: object) -> str:
    """Join address parts without repeating city/state already in the street address."""
    values: list[str] = []
    normalized_values: list[str] = []
    for part in parts:
        value = re.sub(r"\s+", " ", str(part or "")).strip(" ,")
        if not value:
            continue
        normalized = re.sub(r"[^a-z0-9]+", " ", value.casefold()).strip()
        combined = f" {' '.join(normalized_values)} "
        if normalized and f" {normalized} " in combined:
            continue
        values.append(value)
        normalized_values.append(normalized)
    return ", ".join(values) or "-"


def product_description_text(product, fallback: str = "-") -> str:
    candidates = (
        getattr(product, "description", None),
        getattr(product, "full_description", None),
        getattr(product, "short_description", None),
        getattr(product, "product_description", None),
        getattr(product, "variant_name", None),
        getattr(product, "model_number", None),
        fallback,
        getattr(product, "name", None),
        getattr(getattr(product, "family", None), "description", None),
    )
    value = next((item for item in candidates if item and str(item).strip()), "-")
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", unescape(str(value)))).strip() or "-"


def _is_placeholder(value) -> bool:
    text = str(value or "").strip()
    return not text or text.lower().startswith("your ") or text.upper().startswith("YOUR_")


def company_value(value, fallback: str = "") -> str:
    return fallback if _is_placeholder(value) else str(value)


def compact_watts(value) -> str:
    text = str(value or "").replace("Customized", "")
    text = re.sub(r"\([^)]*\)", "", text, flags=re.I)
    matches = re.findall(r"\d+(?:\s*-\s*\d+)?\s*W", text, flags=re.I)
    if matches:
        return " / ".join(re.sub(r"\s+", "", match.upper()) for match in matches)
    return text.strip(" []*/,-") or "-"


def money_html(value) -> str:
    return safe(rupee(value)).replace(" ", "&nbsp;")


def amount_in_words(value: Decimal) -> str:
    ones = ["", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine",
            "Ten", "Eleven", "Twelve", "Thirteen", "Fourteen", "Fifteen", "Sixteen",
            "Seventeen", "Eighteen", "Nineteen"]
    tens = ["", "", "Twenty", "Thirty", "Forty", "Fifty", "Sixty", "Seventy", "Eighty", "Ninety"]

    def under_thousand(number: int) -> str:
        parts: list[str] = []
        if number >= 100:
            parts.extend([ones[number // 100], "Hundred"]); number %= 100
        if number >= 20:
            parts.append(tens[number // 10]); number %= 10
        if number:
            parts.append(ones[number])
        return " ".join(parts)

    rupees = int(value)
    paise = int((value - Decimal(rupees)).quantize(Decimal("0.01")) * 100)
    if rupees == 0:
        words = "Zero"
    else:
        parts: list[str] = []
        for divisor, label in [(10_000_000, "Crore"), (100_000, "Lakh"), (1_000, "Thousand")]:
            if rupees >= divisor:
                parts.extend([under_thousand(rupees // divisor), label]); rupees %= divisor
        if rupees:
            parts.append(under_thousand(rupees))
        words = " ".join(parts)
    suffix = f" and {under_thousand(paise)} Paise" if paise else ""
    return f"Indian Rupees {words}{suffix} Only"


def commercial_page(canvas, doc, label: str, number: str) -> None:
    _page_frame(canvas, doc, f"{label} {number}")


def _base_doc(title: str):
    buf=BytesIO(); doc=SimpleDocTemplate(buf,pagesize=A4,rightMargin=12*mm,leftMargin=12*mm,topMargin=24*mm,bottomMargin=21*mm,title=title)
    return buf,doc


def invoice_pdf(db: Session, inv: m.Invoice) -> bytes:
    items = db.scalars(select(m.InvoiceItem).where(m.InvoiceItem.invoice_id == inv.id)).all()
    customer, order = inv.customer, inv.order
    project = inv.project or order.project
    building = db.get(m.Building, inv.building_id) if inv.building_id else None
    payments = db.scalars(select(m.InvoicePayment).where(m.InvoicePayment.invoice_id == inv.id)).all()
    paid = sum((Decimal(row.amount) for row in payments), Decimal("0"))
    discount_percent = Decimal(order.quotation.discount_percent or 0) if order.quotation else Decimal("0")
    discount_amount = (Decimal(inv.subtotal or 0) * discount_percent / Decimal("100")).quantize(Decimal("0.01"))

    buf, doc = _base_doc(f"Tax Invoice {inv.number}")
    styles = getSampleStyleSheet()
    heading = ParagraphStyle("invoice-heading", parent=styles["Heading1"], fontSize=18, leading=21,
                             textColor=colors.HexColor("#0f2f57"))
    small = ParagraphStyle("invoice-small", parent=styles["Normal"], fontSize=7.3, leading=9)
    cell = ParagraphStyle("invoice-cell", parent=styles["Normal"], fontSize=6.6, leading=8)
    right = ParagraphStyle("invoice-right", parent=cell, fontSize=6, leading=7.2, alignment=TA_RIGHT)
    logo = None
    if settings.company_logo_path:
        from pathlib import Path
        logo_path = Path(settings.company_logo_path).expanduser()
        light_logo_path = logo_path.with_name(f"{logo_path.stem}-light{logo_path.suffix}")
        if light_logo_path.is_file():
            logo_path = light_logo_path
        if logo_path.is_file():
            logo = Image(str(logo_path), width=32 * mm, height=14 * mm, kind="proportional")
    company_title = [logo, Paragraph(f"<b>{safe(settings.company_name)}</b>", heading)] if logo else [Paragraph(f"<b>{safe(settings.company_name)}</b>", heading)]
    header = _wide_table([[company_title, Paragraph("<b>TAX INVOICE</b>", heading)]], [108 * mm, 62 * mm], style=[
        ("VALIGN", (0, 0), (-1, -1), "TOP"), ("ALIGN", (1, 0), (1, 0), "RIGHT"),
        ("LINEBELOW", (0, 0), (-1, -1), 0.8, colors.HexColor("#0f2f57")),
    ])
    company = Paragraph(
        f"{safe(settings.company_address)}<br/>GSTIN: {safe(settings.company_gstin or '-')} &nbsp; | &nbsp; "
        f"PAN: {safe(settings.company_pan or '-')}<br/>{safe(settings.company_phone)} &nbsp; | &nbsp; {safe(settings.company_email)}",
        small,
    )
    terms = order.quotation.payment_terms if order.quotation else "Net 30 Days"
    meta = [["Invoice No.", inv.number], ["Invoice Date", str(inv.invoice_date)], ["Due Date", str(inv.due_date or "-")],
            ["Order No.", order.number], ["Payment Terms", terms], ["Place of Supply", inv.place_of_supply or customer.state or "-"]]
    meta_table = Table([[Paragraph(f"<b>{safe(k)}</b>", small), Paragraph(safe(v), small)] for k, v in meta],
                       colWidths=[30 * mm, 39 * mm], style=[
                           ("LINEBELOW", (0, 0), (-1, -1), 0.3, colors.HexColor("#d7e0eb")),
                           ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f3f7fb")),
                           ("VALIGN", (0, 0), (-1, -1), "TOP"),
                       ])
    bill = Paragraph(f"<b>Bill To</b><br/><b>{safe(customer.company_name)}</b><br/>{safe(customer.address)}<br/>"
                     f"{safe(customer.city)}, {safe(customer.state)}<br/>GSTIN: {safe(customer.gstin or '-')}", small)
    shipping = order.delivery_address or (building.address if building and building.address else project.address) or customer.address
    ship = Paragraph(f"<b>Ship To / Project</b><br/><b>{safe(project.name)}</b><br/>{safe(building.name) if building else 'Project-wide'}<br/>"
                     f"{safe(shipping)}<br/>{safe(project.city)}, {safe(project.state)}", small)
    details = _wide_table([[bill, ship, meta_table]], [50 * mm, 51 * mm, 69 * mm], style=[
        ("LINEBELOW", (0, 0), (-1, -1), 0.4, colors.HexColor("#d7e0eb")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (1, 0), 6),
        ("RIGHTPADDING", (0, 0), (1, 0), 6), ("TOPPADDING", (0, 0), (1, 0), 6),
    ])

    rows = [[Paragraph(f"<b>{safe(x)}</b>", cell) for x in
             ["#", "Product / Model / SKU", "HSN/SAC", "Qty", "Unit", "Rate", "Discount", "Taxable", "Tax", "Line Total"]]]
    line_tax_total = Decimal("0")
    for index, item in enumerate(items, 1):
        product = db.get(m.Product, item.product_id)
        family = product.family.name if product and product.family else item.description
        model = product.model_number if product else None
        gross = Decimal(item.amount or 0)
        line_discount = (gross * discount_percent / Decimal("100")).quantize(Decimal("0.01"))
        taxable = gross - line_discount
        line_tax = (taxable * Decimal(item.tax_rate or 0) / Decimal("100")).quantize(Decimal("0.01"))
        line_tax_total += line_tax
        description = f"<b>{safe(item.description)}</b><br/>{safe(family)}"
        if model:
            description += f" · {safe(model)}"
        description += f"<br/><b>SKU:</b> {safe(item.sku)}"
        rows.append([
            Paragraph(str(index), cell), Paragraph(description, cell), Paragraph(safe(item.hsn_sac or "-"), cell),
            Paragraph(compact_decimal(item.qty), right), Paragraph(safe(item.unit), cell), Paragraph(money_html(item.rate), right),
            Paragraph(f"{percent(discount_percent)}<br/>{money_html(line_discount)}", right), Paragraph(money_html(taxable), right),
            Paragraph(f"{percent(item.tax_rate)}<br/>{money_html(line_tax)}", right), Paragraph(money_html(taxable + line_tax), right),
        ])
    items_table = _wide_table(rows, [6 * mm, 32 * mm, 16 * mm, 10 * mm, 10 * mm, 19 * mm,
                                     18 * mm, 21 * mm, 21 * mm, 21 * mm], repeatRows=1, splitByRow=1)
    items_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f2f57")), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("LINEBELOW", (0, 0), (-1, -1), 0.35, colors.HexColor("#cfd9e6")), ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f7f9fc")]),
        ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))

    taxable_value = Decimal(inv.subtotal or 0) - discount_amount
    totals = [["Subtotal", rupee(inv.subtotal)]]
    if discount_amount:
        totals.append([f"Discount ({percent(discount_percent)})", f"- {rupee(discount_amount)}"])
    totals.append(["Taxable Value", rupee(taxable_value)])
    if Decimal(inv.igst or 0):
        totals.append(["IGST", rupee(inv.igst)])
    else:
        if Decimal(inv.cgst or 0): totals.append(["CGST", rupee(inv.cgst)])
        if Decimal(inv.sgst or 0): totals.append(["SGST", rupee(inv.sgst)])
    totals.extend([["Round Off", rupee(inv.round_off)], ["Grand Total", rupee(inv.grand_total)]])
    totals_table = Table([[Paragraph(f"<b>{safe(k)}</b>" if k == "Grand Total" else safe(k), small),
                           Paragraph(f"<b>{safe(v)}</b>" if k == "Grand Total" else safe(v), right)] for k, v in totals],
                         colWidths=[39 * mm, 39 * mm], hAlign="RIGHT", style=[
                             ("LINEBELOW", (0, 0), (-1, -1), 0.3, colors.HexColor("#cfd9e6")),
                             ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#dcecff")),
                             ("VALIGN", (0, 0), (-1, -1), "TOP"),
                         ])
    amount = Paragraph(f"<b>Amount in Words</b><br/>{safe(amount_in_words(Decimal(inv.grand_total or 0)))}<br/><br/>"
                       f"<b>Payment Status:</b> {safe(inv.status)} &nbsp; | &nbsp; <b>Paid:</b> {safe(rupee(paid))} &nbsp; | &nbsp; "
                       f"<b>Balance:</b> {safe(rupee(Decimal(inv.grand_total or 0) - paid))}", small)
    notes = (order.quotation.notes if order.quotation else None) or "Supply is subject to the accepted commercial terms and applicable warranty."
    footer = Table([[Paragraph(f"<b>Bank / Payment Details</b><br/>{safe(settings.bank_name)}<br/>{safe(settings.bank_account_name)}<br/>"
                              f"A/C: {safe(settings.bank_account_number)}<br/>IFSC: {safe(settings.bank_ifsc)}", small),
                     Paragraph(f"<b>Terms & Notes</b><br/>{safe(terms)}<br/>{safe(notes)}", small),
                     Paragraph(f"<b>Authorized Signatory</b><br/><br/><br/>For {safe(settings.company_name)}", small)]],
                   colWidths=[54 * mm, 70 * mm, 46 * mm], style=[
                       ("VALIGN", (0, 0), (-1, -1), "TOP"), ("LINEBELOW", (0, 0), (-1, -1), 0.4, colors.HexColor("#d7e0eb")),
                       ("LEFTPADDING", (0, 0), (-1, -1), 6), ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                       ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                   ])
    story = [header, Spacer(1, 2 * mm), company, Spacer(1, 4 * mm), details, Spacer(1, 4 * mm),
             items_table, Spacer(1, 4 * mm), _wide_table([[amount, totals_table]], [92 * mm, 78 * mm],
                                                    style=[("VALIGN", (0, 0), (-1, -1), "TOP")]),
             Spacer(1, 5 * mm), footer]
    page = lambda canvas, current_doc: commercial_page(canvas, current_doc, "TAX INVOICE", inv.number)
    doc.build(story, onFirstPage=page, onLaterPages=page)
    return buf.getvalue()


def quotation_pdf(db: Session, q: m.Quotation) -> bytes:
    items = db.scalars(select(m.QuotationItem).where(m.QuotationItem.quotation_id == q.id)).all()
    building = db.get(m.Building, q.building_id) if q.building_id else None
    customer, project, inquiry = q.customer, q.project, q.inquiry
    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        rightMargin=PAGE_MARGIN_X + 6,
        leftMargin=PAGE_MARGIN_X - 6,
        topMargin=31 * mm,
        bottomMargin=22 * mm,
        title=f"Quotation {q.number}",
    )
    styles = getSampleStyleSheet()
    styles["Normal"].fontName = FONT_REGULAR
    styles["BodyText"].fontName = FONT_REGULAR
    company_name = company_value(settings.company_name, "AlphaNumeric Innovations Pvt. Ltd.")
    company_lines = [
        company_value(settings.company_address),
        " | ".join(
            part for part in [
                f"GSTIN: {company_value(settings.company_gstin)}" if company_value(settings.company_gstin) else "",
                f"PAN: {company_value(settings.company_pan)}" if company_value(settings.company_pan) else "",
            ]
            if part
        ),
        " | ".join(
            part for part in [company_value(settings.company_phone), company_value(settings.company_email)] if part
        ),
    ]
    company_details = "<br/>".join(safe(line) for line in company_lines if line) or "Commercial Quotation"
    heading = ParagraphStyle("quotation-heading", parent=styles["Heading1"], fontSize=15,
                             leading=18, textColor=colors.HexColor("#0f2f57"), spaceAfter=0)
    header_detail = ParagraphStyle("quotation-header-detail", parent=styles["Normal"], fontSize=8.3,
                                   leading=10.0, textColor=colors.HexColor("#0f2f57"), alignment=TA_RIGHT)
    header_label = ParagraphStyle("quotation-header-label", parent=header_detail, fontName="Helvetica-Bold",
                                  alignment=TA_RIGHT)
    small = ParagraphStyle("quotation-small", parent=styles["Normal"], fontSize=8, leading=10)
    body = ParagraphStyle("quotation-body", parent=styles["Normal"], fontSize=8.5, leading=11)
    table_text = ParagraphStyle("quotation-table", parent=styles["Normal"], fontSize=7.0, leading=8.2,
                                wordWrap="CJK")
    table_description = ParagraphStyle(
        "quotation-table-description",
        parent=table_text,
        alignment=TA_JUSTIFY,
        wordWrap=None,
        justifyLastLine=1,
    )
    table_right = ParagraphStyle("quotation-table-right", parent=table_text, alignment=TA_RIGHT)
    table_center = ParagraphStyle("quotation-table-center", parent=table_text, alignment=TA_CENTER)
    table_header = ParagraphStyle("quotation-table-header", parent=table_text, fontName="Helvetica-Bold",
                                  textColor=colors.white)
    table_header_center = ParagraphStyle("quotation-table-header-center", parent=table_header, alignment=TA_CENTER)
    table_header_right = ParagraphStyle("quotation-table-header-right", parent=table_header, alignment=TA_RIGHT)
    detail_label = ParagraphStyle("quotation-detail-label", parent=small, fontSize=7.5, leading=9,
                                  textColor=colors.HexColor("#244766"))
    detail_value = ParagraphStyle("quotation-detail-value", parent=small, fontSize=7.8, leading=9.5)
    detail_title = ParagraphStyle("quotation-detail-title", parent=small, fontName="Helvetica-Bold",
                                  textColor=colors.white, fontSize=7.5, leading=9)

    header = _wide_table([
        [Paragraph(f"<b>{safe(company_name)}</b>", heading),
         Paragraph(f"<b>QUOTATION</b><br/><font size='8'>{safe(q.number)}</font>", heading)],
        [Paragraph(company_details, small), ""],
    ], [112 * mm, 58 * mm], style=[
        ("VALIGN", (0, 0), (-1, -1), "TOP"), ("ALIGN", (1, 0), (1, 0), "RIGHT"),
        ("LINEBELOW", (0, 1), (-1, 1), 0.8, colors.HexColor("#0f2f57")),
        ("BOTTOMPADDING", (0, 1), (-1, 1), 7),
    ])

    def info_box(title: str, entries: list[tuple[str, object]], width: float, label_ratio: float = 0.34) -> Table:
        data = [[Paragraph(safe(title), detail_title), ""]]
        data.extend([
            [Paragraph(f"<b>{safe(label)}</b>", detail_label), Paragraph(safe(value), detail_value)]
            for label, value in entries
        ])
        return Table(data, colWidths=[width * label_ratio, width * (1 - label_ratio)],
                     rowHeights=[6 * mm, 6.5 * mm, 6.5 * mm, 10 * mm, 6.5 * mm, 6.5 * mm, 6.5 * mm], style=[
            ("SPAN", (0, 0), (-1, 0)),
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f2f57")),
            ("BACKGROUND", (0, 1), (0, -1), colors.HexColor("#edf3f9")),
            ("BOX", (0, 0), (-1, -1), 0.6, colors.HexColor("#9fb4cc")),
            ("INNERGRID", (0, 1), (-1, -1), 0.45, colors.HexColor("#b8c9dc")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ])

    prepared_for = info_box("Prepared For", [
        ("Company", customer.company_name),
        ("Contact", customer.contact_person or "-"),
        ("Address", format_address(customer.address, customer.city, customer.state)),
        ("GSTIN", customer.gstin or "-"),
        ("", ""),
        ("", ""),
    ], 54 * mm)
    project_box = info_box("Project", [
        ("Project", project.name),
        ("Scope", building.name if building else "Project-wide scope"),
        ("Site", format_address(project.address, project.city, project.state)),
        ("Prepared By", project.owner.name if project.owner else "-"),
        ("", ""),
        ("", ""),
    ], 54 * mm)
    metadata = info_box("Quotation Details", [
        ("Quotation No.", q.number),
        ("Quotation Date", str(q.quotation_date)),
        ("Valid Until", str(q.valid_until or "-")),
        ("Revision", str(q.revision or 1)),
        ("Inquiry", inquiry.number if inquiry else "-"),
        ("Status", q.status),
    ], 72 * mm, label_ratio=0.34)
    details = _wide_table([[prepared_for, project_box, metadata]], [54 * mm, 54 * mm, 72 * mm], style=[
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
    ])

    rows = [[
        Paragraph("S.No.", table_header),
        Paragraph("Type", table_header),
        Paragraph("Product Description", table_header),
        Paragraph("Watts", table_header),
        Paragraph("Qty", table_header),
        Paragraph("Unit", table_header),
        Paragraph("Rate", table_header),
        Paragraph("Amount", table_header),
    ]]
    display_subtotal = Decimal("0")
    display_tax_total = Decimal("0")
    display_tax_rate = Decimal("0")
    for index, item in enumerate(items, 1):
        from .catalogue_service import snapshot_product
        product = snapshot_product(db,item.product,item.catalogue_snapshot)
        # Catalogue snapshots preserve commercial values, but older snapshots may
        # not contain the catalogue Description field. Always display the current
        # product copy, with the quotation label retained as the final fallback.
        product_description = product_description_text(item.product, item.description)
        model_number = product.model_number or product.variant_name or item.sku or "-"
        spec_values = _visible_spec_map(db, product)
        wattage = compact_watts(next(
            (
                spec_values[_spec_key(key)]
                for key in ("wattage", "watt", "watts", "power", "power consumption")
                if _spec_key(key) in spec_values
            ),
            "-",
        ))
        line_amount = Decimal(item.amount or 0)
        item_tax_rate = Decimal(item.tax_rate or 0)
        line_tax = (line_amount * item_tax_rate / Decimal("100")).quantize(Decimal("0.01"))
        display_subtotal += line_amount
        display_tax_total += line_tax
        if item_tax_rate > display_tax_rate:
            display_tax_rate = item_tax_rate
        rows.append([
            Paragraph(str(index), table_text),
            Paragraph(safe(model_number), table_text),
            Paragraph(safe(product_description), table_description),
            Paragraph(safe(wattage), table_text),
            Paragraph(compact_decimal(item.qty), table_text),
            Paragraph(safe(product.unit), table_text),
            Paragraph(quotation_price_html(item.rate), table_text),
            Paragraph(quotation_price_html(line_amount), table_text),
        ])
    item_table = _wide_table(rows, [10 * mm, 25 * mm, 62 * mm, 19 * mm, 13 * mm, 12 * mm, 22 * mm, 23 * mm],
                       repeatRows=1, style=[
                           ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f2f57")),
                           ("BOX", (0, 0), (-1, -1), 0.6, colors.HexColor("#9fb4cc")),
                           ("INNERGRID", (0, 0), (-1, -1), 0.45, colors.HexColor("#b8c9dc")),
                           ("LINEBELOW", (0, 0), (-1, 0), 0.6, colors.HexColor("#0f2f57")),
                           ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                           ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                           ("LEFTPADDING", (0, 0), (-1, -1), 4),
                           ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                           ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                       ])

    display_grand_total = display_subtotal + display_tax_total
    half_tax_rate = (display_tax_rate / Decimal("2")).quantize(Decimal("0.01"))
    half_tax_amount = (display_tax_total / Decimal("2")).quantize(Decimal("0.01"))
    totals_width = (28 + 37.65) * mm
    amount_width = 180 * mm - totals_width
    totals_row_heights = [7 * mm, 7 * mm, 7 * mm, 7 * mm]
    totals_data = [["Subtotal", quotation_price(display_subtotal)],
                   [f"CGST {percent(half_tax_rate)}", quotation_price(half_tax_amount)],
                   [f"SGST {percent(half_tax_rate)}", quotation_price(display_tax_total - half_tax_amount)],
                #    [f"Total GST {percent(display_tax_rate)}", rupee(display_tax_total)],
                   ["Grand Total", quotation_price(display_grand_total)]]
    totals = Table(totals_data, colWidths=[28 * mm, 37.65 * mm], rowHeights=totals_row_heights, hAlign="RIGHT", style=[
        ("BOX", (0, 0), (-1, -1), 0.9, colors.HexColor("#7f98b3")),
        ("INNERGRID", (0, 0), (-1, -1), 0.65, colors.HexColor("#9fb4cc")),
        ("ALIGN", (1, 0), (1, -1), "RIGHT"), ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("FONTNAME", (0, 0), (-1, -1), FONT_REGULAR),
        ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#dcecff")),
        ("FONTNAME", (0, -1), (-1, -1), FONT_BOLD),
        ("LEFTPADDING", (0, 0), (-1, -1), 6), ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ])
    amount = Table(
        [[Paragraph(f"<b>Amount in Words</b><br/>{safe(amount_in_words(display_grand_total))}", body)]],
        colWidths=[amount_width],
        rowHeights=[sum(totals_row_heights)],
        style=[
            ("BOX", (0, 0), (-1, -1), 0.9, colors.HexColor("#7f98b3")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ],
    )
    terms_heading = ParagraphStyle("quotation-terms-heading", parent=body, fontName="Helvetica-Bold",
                                   textColor=colors.white, fontSize=8, leading=10)
    terms_conditions = _wide_table([
        [Paragraph("<b>Terms and Conditions</b>", terms_heading), ""],
        [Paragraph("Payment Terms", small), Paragraph(safe(q.payment_terms or "-"), body)],
        [Paragraph("Delivery Terms", small), Paragraph(safe(q.delivery_terms or "As mutually agreed and subject to stock availability."), body)],
        [Paragraph("Warranty", small), Paragraph(safe(q.warranty_terms or "As per the applicable product warranty terms."), body)],
        [Paragraph("Notes", small), Paragraph(safe(q.notes or "Prices and delivery are subject to this quotation validity."), body)],
        [Paragraph("Validity", small), Paragraph("This quotation is valid only up to the validity date mentioned above.", body)],
        [Paragraph("Prices", small), Paragraph("Prices are based on the current scope and may change if quantities, specifications or site requirements are revised.", body)],
        [Paragraph("Taxes", small), Paragraph("GST and other statutory charges will be applied as per government rules at the time of billing.", body)],
        [Paragraph("Delivery", small), Paragraph("Delivery timelines are subject to material availability, payment clearance and mutually agreed project schedule.", body)],
        [Paragraph("Installation", small), Paragraph("Installation, commissioning and site support are included only when specifically mentioned in the final scope.", body)],
        [Paragraph("Cancellation", small), Paragraph("Order cancellation, hold or changes after confirmation may attract charges for procured or customized materials.", body)],
    ], [34 * mm, 136 * mm], style=[
        ("SPAN", (0, 0), (-1, 0)),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f2f57")),
        ("BACKGROUND", (0, 1), (0, -1), colors.HexColor("#edf3f9")),
        ("BOX", (0, 0), (-1, -1), 0.6, colors.HexColor("#9fb4cc")),
        ("INNERGRID", (0, 1), (-1, -1), 0.45, colors.HexColor("#b8c9dc")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6), ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ])
    bank_details = Table([
        [Paragraph("<b>Bank Details</b>", terms_heading), ""],
        [Paragraph("Account Name", small), Paragraph(safe(company_value(settings.bank_account_name, company_name)), small)],
        [Paragraph("Account No.", small), Paragraph(safe(company_value(settings.bank_account_number, "-")), small)],
        [Paragraph("IFSC Code", small), Paragraph(safe(company_value(settings.bank_ifsc, "-")), small)],
        [Paragraph("Bank Name", small), Paragraph(safe(company_value(settings.bank_name, "-")), small)],
    ], colWidths=[30 * mm, 62 * mm], rowHeights=[8 * mm, 8 * mm, 8 * mm, 8 * mm, 8 * mm], style=[
        ("SPAN", (0, 0), (-1, 0)),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f2f57")),
        ("BACKGROUND", (0, 1), (0, -1), colors.HexColor("#edf3f9")),
        ("BOX", (0, 0), (-1, -1), 0.6, colors.HexColor("#9fb4cc")),
        ("INNERGRID", (0, 1), (-1, -1), 0.45, colors.HexColor("#b8c9dc")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6), ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ])
    signatory = Table([
        [Paragraph(f"For {safe(company_name)}", body)],
        [Paragraph("", body)],
        [Paragraph("<b>Authorized Signatory</b>", body)],
    ], colWidths=[78 * mm], rowHeights=[8 * mm, 24 * mm, 8 * mm], style=[
        ("BOX", (0, 0), (-1, -1), 0.6, colors.HexColor("#9fb4cc")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ALIGN", (0, 0), (-1, -1), "LEFT"),
        ("LEFTPADDING", (0, 0), (-1, -1), 8), ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 8), ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ])

    story = [details, Spacer(1, 5 * mm), item_table, Spacer(1, 4 * mm),
             _wide_table([[amount, totals]], [amount_width, totals_width],
                         style=[
                             ("VALIGN", (0, 0), (-1, -1), "TOP"),
                             ("LEFTPADDING", (0, 0), (-1, -1), 0),
                             ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                             ("TOPPADDING", (0, 0), (-1, -1), 0),
                             ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
                         ]),
             Spacer(1, 5 * mm), terms_conditions, Spacer(1, 4 * mm),
             _wide_table([[bank_details, "", signatory]], [92 * mm, 10 * mm, 78 * mm], style=[
                 ("VALIGN", (0, 0), (-1, -1), "TOP"),
                 ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                 ("TOPPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
             ])]
    def page(canvas, current_doc):
        canvas.saveState()
        page_w, page_h = A4
        table_left = current_doc.leftMargin + (current_doc.width - 180 * mm) / 2
        table_right = table_left + 180 * mm
        header_bottom = page_h - 24 * mm
        canvas.setFillColor(colors.white)
        canvas.rect(0, header_bottom, page_w, page_h - header_bottom, fill=1, stroke=0)
        _book_draw_logo(canvas, table_left, page_h - 20 * mm, 48 * mm, 14 * mm, dark=False)
        header_text = Paragraph(
            f"<b>AlphaNumeric Innovations Pvt. Ltd. </b><br/>"
            "320 Fifth Floor, East Avenue, Ayyappa <br/>"
            "Society, Madhapur, Hyderabad 500081",
            header_detail,
        )
        header_width = 86 * mm
        header_height = header_text.wrap(header_width, 17 * mm)[1]
        header_text.drawOn(canvas, table_right - header_width, page_h - 20 * mm + (14 * mm - header_height) / 2)
        canvas.setFillColor(colors.HexColor("#F8B817"))
        canvas.rect(table_left, header_bottom - 1.2 * mm, table_right - table_left, 1.2 * mm, fill=1, stroke=0)
        canvas.setStrokeColor(colors.HexColor("#9BB8D4"))
        canvas.setLineWidth(0.5)
        canvas.line(table_left, 16 * mm, table_right, 16 * mm)
        canvas.setFillColor(colors.HexColor("#0f2f57"))
        canvas.setFont("Helvetica", 7)
        canvas.drawString(table_left, 11 * mm, "Generated: " + datetime.now().strftime("%d %b %Y"))
        canvas.setFillColor(colors.HexColor("#F8B817"))
        canvas.rect(table_right - 18 * mm, 10.8 * mm, 0.8 * mm, 4 * mm, fill=1, stroke=0)
        canvas.setFillColor(colors.HexColor("#0f2f57"))
        canvas.drawRightString(table_right, 11 * mm, f"Page {current_doc.page}")
        canvas.restoreState()
    doc.build(story, onFirstPage=page, onLaterPages=page)
    return buf.getvalue()
