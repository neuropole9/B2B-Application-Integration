from __future__ import annotations

import html
import re
from datetime import date
from io import BytesIO
from pathlib import Path
from typing import Callable

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from .schemas import PurchaseOrderDocument


PAGE_W, PAGE_H = A4
LEFT = 20 * mm
RIGHT = 20 * mm
TOP = 31 * mm
BOTTOM = 45 * mm


def safe_filename(value: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", value.strip()).strip("._-")
    return cleaned or "Purchase_Order"


def money(value) -> str:
    amount = f"{value:,.2f}"
    whole, fraction = amount.split(".")
    digits = whole.replace(",", "")
    if len(digits) > 3:
        last_three = digits[-3:]
        preceding = digits[:-3]
        groups = []
        while preceding:
            groups.insert(0, preceding[-2:])
            preceding = preceding[:-2]
        whole = ",".join(groups + [last_three])
    else:
        whole = digits
    return f"{whole}.{fraction}"


def _paragraph(value: str, style: ParagraphStyle) -> Paragraph:
    escaped = html.escape(value or "").replace("\n", "<br/>")
    return Paragraph(escaped or "&#160;", style)


def _image_reader(asset_loader: Callable[[int | None], bytes | None], asset_id: int | None):
    content = asset_loader(asset_id) if asset_id else None
    return ImageReader(BytesIO(content)) if content else None


def build_purchase_order_pdf(
    document: PurchaseOrderDocument,
    asset_loader: Callable[[int | None], bytes | None],
) -> tuple[bytes, str]:
    buffer = BytesIO()
    pdf = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=LEFT,
        rightMargin=RIGHT,
        topMargin=TOP,
        bottomMargin=BOTTOM,
        title=f"Purchase Order {document.purchaseOrderNumber}",
        author=document.company.legalName,
    )
    styles = getSampleStyleSheet()
    body = ParagraphStyle(
        "POBody",
        parent=styles["BodyText"],
        fontName="Times-Roman",
        fontSize=10,
        leading=12.5,
        spaceAfter=2.2 * mm,
        alignment=TA_LEFT,
    )
    compact = ParagraphStyle(
        "POCompact",
        parent=body,
        fontSize=9,
        leading=11,
        spaceAfter=0,
    )
    title = ParagraphStyle(
        "POTitle",
        parent=body,
        fontName="Times-Bold",
        fontSize=15,
        leading=18,
        alignment=TA_CENTER,
        spaceAfter=5 * mm,
    )
    table_header = ParagraphStyle(
        "POTableHeader",
        parent=compact,
        fontName="Times-Bold",
        alignment=TA_CENTER,
    )
    amount_style = ParagraphStyle(
        "POAmount",
        parent=compact,
        alignment=TA_RIGHT,
    )
    term_heading = ParagraphStyle(
        "POTermHeading",
        parent=body,
        fontName="Times-Bold",
        keepWithNext=True,
        spaceBefore=2.2 * mm,
        spaceAfter=1 * mm,
    )

    company = document.company
    if company.logoAssetId:
        logo = _image_reader(asset_loader, company.logoAssetId)
    elif company.useDefaultLogo:
        default_logo = Path(__file__).parent / "assets" / "alpha-logo-header-v1.png"
        logo = ImageReader(BytesIO(default_logo.read_bytes()))
    else:
        logo = None
    seal = (
        _image_reader(asset_loader, company.sealAssetId)
        if company.includeSeal
        else None
    )
    signature = (
        _image_reader(asset_loader, company.signatureAssetId)
        if company.includeSignature
        else None
    )

    def draw_page(canvas, doc):
        canvas.saveState()
        if logo:
            width, height = logo.getSize()
            scale = min(32 * mm / width, 16 * mm / height)
            canvas.drawImage(
                logo,
                PAGE_W - RIGHT - width * scale,
                PAGE_H - 24 * mm - height * scale,
                width=width * scale,
                height=height * scale,
                preserveAspectRatio=True,
                mask="auto",
            )
        if seal:
            width, height = seal.getSize()
            scale = min(21 * mm / width, 21 * mm / height)
            canvas.drawImage(
                seal,
                PAGE_W - RIGHT - 29 * mm,
                24 * mm,
                width=width * scale,
                height=height * scale,
                preserveAspectRatio=True,
                mask="auto",
            )
        if signature:
            width, height = signature.getSize()
            scale = min(27 * mm / width, 13 * mm / height)
            canvas.drawImage(
                signature,
                PAGE_W - RIGHT - 58 * mm,
                27 * mm,
                width=width * scale,
                height=height * scale,
                preserveAspectRatio=True,
                mask="auto",
            )
        canvas.setStrokeColor(colors.black)
        canvas.setLineWidth(0.45)
        canvas.line(LEFT, 19 * mm, PAGE_W - RIGHT, 19 * mm)
        footer_name = ParagraphStyle(
            "POFooterName",
            fontName="Times-Bold",
            fontSize=8.5,
            leading=9.5,
            alignment=TA_CENTER,
        )
        footer_details = ParagraphStyle(
            "POFooterDetails",
            fontName="Times-Roman",
            fontSize=7.3,
            leading=8.3,
            alignment=TA_CENTER,
        )
        footer_title = Paragraph(
            html.escape(company.footerName.upper()), footer_name
        )
        footer_title.wrap(PAGE_W - LEFT - RIGHT, 4 * mm)
        footer_title.drawOn(canvas, LEFT, 14 * mm)
        footer = Paragraph(
            f"CIN: {html.escape(company.cin)}<br/>"
            f"ADDRESS: {html.escape(company.footerAddress)}",
            footer_details,
        )
        _, footer_height = footer.wrap(PAGE_W - LEFT - RIGHT, 8 * mm)
        footer.drawOn(
            canvas,
            LEFT,
            3 * mm + max(0, 8 * mm - footer_height),
        )
        canvas.restoreState()

    story = [
        Paragraph("<u>PURCHASE ORDER</u>", title),
    ]

    order_date: date = document.purchaseOrderDate
    meta = Table(
        [[
            _paragraph(f"P.O.No: {document.purchaseOrderNumber}", body),
            _paragraph(f"Dated: {order_date.strftime('%d.%m.%Y')}", body),
        ]],
        colWidths=[(PAGE_W - LEFT - RIGHT) / 2] * 2,
    )
    meta.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("ALIGN", (1, 0), (1, 0), "RIGHT"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4 * mm),
            ]
        )
    )
    story.append(meta)

    address_rows = [[
        Paragraph(
            "<b>From,</b><br/>"
            + "<b>"
            + html.escape(company.displayName)
            + "</b><br/>"
            + html.escape(company.address).replace("\n", "<br/>")
            + (
                "<br/>GSTIN: " + html.escape(company.gstin)
                if company.gstin
                else ""
            ),
            body,
        ),
        Paragraph(
            "<b>To,</b><br/>"
            + "<b>"
            + html.escape(document.supplier.companyName)
            + "</b><br/>"
            + html.escape(document.supplier.address).replace("\n", "<br/>")
            + (
                "<br/>GSTIN: " + html.escape(document.supplier.gstin)
                if document.supplier.gstin and document.supplier.includeGstin
                else ""
            ),
            body,
        ),
    ]]
    address = Table(address_rows, colWidths=[(PAGE_W - LEFT - RIGHT) / 2] * 2)
    address.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 7 * mm),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4 * mm),
            ]
        )
    )
    story.append(address)
    story.append(_paragraph(document.salutation, body))
    story.append(Paragraph("<b>Sub:</b> " + html.escape(document.subject), body))
    story.append(Paragraph("<b>Ref:</b> " + html.escape(document.reference), body))
    story.append(_paragraph(document.introduction, body))
    story.append(Spacer(1, 2 * mm))

    usable_width = PAGE_W - LEFT - RIGHT
    widths = [
        usable_width * 0.06,
        usable_width * 0.49,
        usable_width * 0.07,
        usable_width * 0.07,
        usable_width * 0.15,
        usable_width * 0.16,
    ]
    headers = [
        "S. No.",
        "Material Description",
        "Units",
        "Qty",
        "Unit Rate (in Rs)",
        "Amount (in Rs)",
    ]
    rows = [[_paragraph(value, table_header) for value in headers]]
    total = 0
    for serial, item in enumerate(document.materials, start=1):
        calculated = item.quantity * item.unitRate
        effective = (
            item.manualAmountOverride
            if item.manualAmountOverride is not None
            else calculated
        )
        total += effective
        rows.append(
            [
                _paragraph(str(serial), compact),
                _paragraph(item.description, compact),
                _paragraph(item.unit, compact),
                _paragraph(format(item.quantity.normalize(), "f"), compact),
                _paragraph(money(item.unitRate), amount_style),
                _paragraph(money(effective), amount_style),
            ]
        )
    rows.append(
        [
            Paragraph("<b>Total Amount (in Rs)</b>", amount_style),
            "",
            "",
            "",
            "",
            Paragraph(f"<b>{money(total)}</b>", amount_style),
        ]
    )
    materials = Table(rows, colWidths=widths, repeatRows=1, splitByRow=1)
    materials.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.45, colors.black),
                ("BACKGROUND", (0, 0), (-1, 0), colors.white),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("ALIGN", (0, 1), (0, -1), "CENTER"),
                ("ALIGN", (2, 1), (3, -1), "CENTER"),
                ("ALIGN", (4, 1), (-1, -1), "RIGHT"),
                ("SPAN", (0, -1), (4, -1)),
                ("ALIGN", (0, -1), (4, -1), "RIGHT"),
                ("LEFTPADDING", (0, 0), (-1, -1), 3),
                ("RIGHTPADDING", (0, 0), (-1, -1), 3),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(materials)
    story.append(Spacer(1, 3 * mm))
    for paragraph in document.closingParagraphs:
        story.append(_paragraph(paragraph, body))

    selected_terms = [term for term in document.terms if term.selected]
    if selected_terms:
        story.append(PageBreak())
        story.append(Paragraph("<u>TERMS &amp; CONDITIONS</u>", title))
        for number, term in enumerate(selected_terms, start=1):
            story.append(
                Paragraph(
                    f"{number}. {html.escape(term.title)}:",
                    term_heading,
                )
            )
            paragraphs = term.description.split("\n\n")
            for text in paragraphs:
                story.append(_paragraph(text, body))

    pdf.build(story, onFirstPage=draw_page, onLaterPages=draw_page)
    filename = f"Purchase_Order_{safe_filename(document.purchaseOrderNumber)}.pdf"
    return buffer.getvalue(), filename
