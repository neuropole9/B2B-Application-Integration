from decimal import Decimal, ROUND_HALF_UP
from html import escape
from io import BytesIO
import os
from pathlib import Path
from types import SimpleNamespace

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import (
    Image,
    LongTable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from .calculations import amount_to_words
from .schemas import default_declarations
from .signature import (
    DEFAULT_SIGNATURE_PATH,
    decode_signature_data_url,
    signature_storage_path,
)


_BLACK = colors.black
PAGE_WIDTH, _ = A4
LEFT_MARGIN = 11 * mm
RIGHT_MARGIN = 11 * mm
TOTAL_CONTENT_WIDTH = PAGE_WIDTH - LEFT_MARGIN - RIGHT_MARGIN
LEFT_COLUMN_WIDTH = TOTAL_CONTENT_WIDTH * 0.48
RIGHT_COLUMN_WIDTH = TOTAL_CONTENT_WIDTH - LEFT_COLUMN_WIDTH
METADATA_LABEL_WIDTH = RIGHT_COLUMN_WIDTH * 0.4
METADATA_VALUE_WIDTH = RIGHT_COLUMN_WIDTH - METADATA_LABEL_WIDTH
UPPER_INFO_COLUMN_WIDTHS = (
    LEFT_COLUMN_WIDTH,
    METADATA_LABEL_WIDTH,
    METADATA_VALUE_WIDTH,
)
CELL_PADDING = 3
_RULE = 0.45


def _register_fonts():
    font_dir = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
    font_pairs = (
        (font_dir / "calibri.ttf", font_dir / "calibrib.ttf"),
        (
            Path("/usr/share/fonts/truetype/crosextra/Carlito-Regular.ttf"),
            Path("/usr/share/fonts/truetype/crosextra/Carlito-Bold.ttf"),
        ),
    )
    selected_fonts = next(
        (
            (regular_path, bold_path)
            for regular_path, bold_path in font_pairs
            if regular_path.is_file() and bold_path.is_file()
        ),
        None,
    )
    if selected_fonts is None:
        expected = " or ".join(
            f"{regular_path} and {bold_path}"
            for regular_path, bold_path in font_pairs
        )
        raise FileNotFoundError(
            "Calibri-compatible fonts are required for invoice PDFs. "
            f"Expected {expected}."
        )
    regular_path, bold_path = selected_fonts

    registered = set(pdfmetrics.getRegisteredFontNames())
    if "InvoiceCalibri" not in registered:
        pdfmetrics.registerFont(TTFont("InvoiceCalibri", str(regular_path)))
    if "InvoiceCalibri-Bold" not in registered:
        pdfmetrics.registerFont(TTFont("InvoiceCalibri-Bold", str(bold_path)))
    pdfmetrics.registerFontFamily(
        "InvoiceCalibri",
        normal="InvoiceCalibri",
        bold="InvoiceCalibri-Bold",
        italic="InvoiceCalibri",
        boldItalic="InvoiceCalibri-Bold",
    )


def _decimal(value):
    return Decimal(str(value if value is not None else 0))


def money(value):
    return f"{_decimal(value).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP):,.2f}"


def _text(value):
    return escape(str(value if value is not None else "").strip()).replace("\n", "<br/>")


def _company_name(name):
    name = str(name or "").strip()
    if not name:
        return ""
    return name if name.casefold().startswith("m/s.") else f"M/s. {name}"


def _snapshot_value(invoice, field, company, company_field):
    value = getattr(invoice, field, None)
    if value is None:
        return getattr(company, company_field, None)
    return value


def _invoice_company(invoice):
    company = invoice.company
    return SimpleNamespace(
        name=_snapshot_value(invoice, "company_name", company, "name"),
        address=_snapshot_value(invoice, "company_address", company, "address"),
        gstin=_snapshot_value(invoice, "company_gstin", company, "gstin"),
        state=_snapshot_value(invoice, "company_state", company, "state"),
        state_code=_snapshot_value(invoice, "company_state_code", company, "state_code"),
        phone=_snapshot_value(invoice, "company_phone", company, "phone"),
        email=_snapshot_value(invoice, "company_email", company, "email"),
        account_holder=_snapshot_value(invoice, "bank_account_holder", company, "account_holder"),
        bank_name=_snapshot_value(invoice, "bank_name", company, "bank_name"),
        account_number=_snapshot_value(invoice, "bank_account_number", company, "account_number"),
        branch=_snapshot_value(invoice, "bank_branch", company, "branch"),
        ifsc=_snapshot_value(invoice, "bank_ifsc", company, "ifsc"),
    )


def _date(value):
    return value.strftime("%d-%m-%Y") if hasattr(value, "strftime") else _text(value)


def _quantity(value):
    return format(_decimal(value).normalize(), "f")


def _rate(value):
    normalized = _decimal(value).normalize()
    return f"{format(normalized, 'f')}%"


def _style(name, parent, **kwargs):
    return ParagraphStyle(name, parent=parent, **kwargs)


def _cell_padding(left=CELL_PADDING, right=CELL_PADDING, top=3, bottom=3):
    return [
        ("LEFTPADDING", (0, 0), (-1, -1), left),
        ("RIGHTPADDING", (0, 0), (-1, -1), right),
        ("TOPPADDING", (0, 0), (-1, -1), top),
        ("BOTTOMPADDING", (0, 0), (-1, -1), bottom),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]


def _invoice_table(data, column_widths, *, long=False, **kwargs):
    source_width = sum(column_widths)
    if source_width <= 0:
        raise ValueError("Invoice table column widths must have a positive total")
    scaled_widths = [
        width * TOTAL_CONTENT_WIDTH / source_width
        for width in column_widths[:-1]
    ]
    scaled_widths.append(TOTAL_CONTENT_WIDTH - sum(scaled_widths))
    table_type = LongTable if long else Table
    table = table_type(
        data,
        colWidths=scaled_widths,
        hAlign="LEFT",
        spaceBefore=0,
        spaceAfter=0,
        **({"splitByRow": 1, "splitInRow": 1} if long else {}),
        **kwargs,
    )
    return table


def _draw_footer(canvas: Canvas, _doc):
    canvas.saveState()
    canvas.setFillColor(_BLACK)
    canvas.setFont("InvoiceCalibri", 7.5)
    canvas.drawCentredString(
        PAGE_WIDTH / 2,
        7 * mm,
        "Auto Generated Invoice",
    )
    canvas.restoreState()


def _metadata_value(value, style):
    if isinstance(value, Paragraph):
        return value
    return Paragraph(_text(value), style)


def _company_block(company, style):
    rows = [f"<b>{_text(_company_name(company.name))}</b>"]
    for label, value in (
        ("Address", company.address),
        ("GSTIN/UIN", company.gstin),
        ("State Name", company.state),
        ("State Code", company.state_code),
        ("Contact", company.phone),
        ("Email", company.email),
    ):
        if value:
            rows.append(f"<b>{label}:</b> {_text(value)}")
    return Paragraph("<br/>".join(rows), style)


def _customer_block(heading, invoice, style, prefix):
    if prefix == "consignee":
        buyer_fallback = {
            "consignee_name": "customer_name",
            "consignee_address": "customer_address",
            "consignee_gstin": "customer_gstin",
            "consignee_state": "customer_state",
            "consignee_state_code": "customer_state_code",
            "consignee_phone": "customer_phone",
            "consignee_email": "customer_email",
        }
        values = {
            field: getattr(invoice, field, None)
            for field in buyer_fallback
        }
        for field, fallback in buyer_fallback.items():
            if values[field] is None:
                values[field] = getattr(invoice, fallback, None)
    else:
        values = {
            "consignee_name": invoice.customer_name,
            "consignee_address": invoice.customer_address,
            "consignee_gstin": invoice.customer_gstin,
            "consignee_state": invoice.customer_state,
            "consignee_state_code": invoice.customer_state_code,
            "consignee_phone": invoice.customer_phone,
            "consignee_email": invoice.customer_email,
        }
    rows = [
        f"<b>{_text(heading)}</b>",
        f"<b>{_text(values['consignee_name'])}</b>",
    ]
    if values["consignee_address"]:
        rows.append(_text(values["consignee_address"]))
    for label, value in (
        ("GSTIN/UIN", values["consignee_gstin"]),
        ("State Name", values["consignee_state"]),
        ("State Code", values["consignee_state_code"]),
        ("Contact", values["consignee_phone"]),
        ("Email", values["consignee_email"]),
    ):
        if value:
            rows.append(f"<b>{label}:</b> {_text(value)}")
    return Paragraph("<br/>".join(rows), style)


def _reference_value(reference, reference_date):
    values = [
        str(reference or "").strip(),
        _date(reference_date) if reference_date else "",
    ]
    return " / ".join(value for value in values if value)


def _upper_information_table(invoice, company, styles):
    invoice_date_value = Paragraph(
        f"{_text(_date(invoice.invoice_date))}<br/>"
        f"<font size='6.5'>Due Date: {_text(_date(invoice.due_date))}</font>",
        styles["metadata_value"],
    )
    fields = [
        ("Invoice No.", invoice.invoice_number),
        ("Dated", invoice_date_value),
        ("Delivery Note", invoice.delivery_note),
        ("Mode/Terms of Payment", invoice.payment_terms),
        (
            "Reference No. & Date",
            _reference_value(invoice.reference_no, invoice.reference_date),
        ),
        ("Other References", invoice.other_references),
        ("Buyer's Order No.", invoice.buyers_order_no),
        (
            "Dated (Buyer's Order Date)",
            _date(invoice.buyers_order_date) if invoice.buyers_order_date else "",
        ),
        ("Dispatch Doc No.", invoice.dispatch_document_no),
        (
            "Delivery Note Date",
            _date(invoice.delivery_note_date) if invoice.delivery_note_date else "",
        ),
        ("Dispatched through", invoice.dispatched_through),
        ("Destination", invoice.destination),
        ("Terms of Delivery", invoice.terms_of_delivery),
    ]

    left_blocks = {
        0: _company_block(company, styles["left_block"]),
        6: _customer_block("Consignee (Ship to)", invoice, styles["left_block"], "consignee"),
        10: _customer_block("Buyer (Bill to)", invoice, styles["left_block"], "buyer"),
    }
    spans = [(0, 0, 0, 5), (0, 6, 0, 9), (0, 10, 0, 12)]
    rows = []
    for index, (label, value) in enumerate(fields):
        rows.append([
            left_blocks.get(index, ""),
            Paragraph(_text(label) + ":", styles["metadata_label"]),
            _metadata_value(value, styles["metadata_value"]),
        ])

    table = _invoice_table(rows, UPPER_INFO_COLUMN_WIDTHS)
    commands = [
        ("BOX", (0, 0), (-1, -1), _RULE, _BLACK),
        ("INNERGRID", (1, 0), (2, -1), _RULE, _BLACK),
        ("LINEBEFORE", (1, 0), (1, -1), _RULE, _BLACK),
        ("LINEBELOW", (0, 5), (0, 5), _RULE, _BLACK),
        ("LINEBELOW", (0, 9), (0, 9), _RULE, _BLACK),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("MINROWHEIGHT", (1, 0), (-1, -1), 6 * mm),
        *_cell_padding(left=4, right=4, top=2.2, bottom=2.2),
    ]
    commands.extend(
        ("SPAN", (start_col, start_row), (end_col, end_row))
        for start_col, start_row, end_col, end_row in spans
    )
    table.setStyle(TableStyle(commands))
    return table


def _item_tax_totals(items):
    totals = {}
    for item in items:
        rate = _decimal(item.gst_rate)
        row = totals.setdefault(
            rate,
            {"cgst": Decimal("0"), "sgst": Decimal("0"), "igst": Decimal("0")},
        )
        for field in ("cgst", "sgst", "igst"):
            row[field] += _decimal(getattr(item, field))
    return totals


def _product_table(invoice, styles, interstate):
    heading = styles["table_heading"]
    amount = styles["amount"]
    bold_amount = styles["bold_amount"]
    item_text = styles["item_text"]
    rows = [[
        Paragraph("S. No", heading),
        Paragraph("Description of Goods", heading),
        Paragraph("Unit", heading),
        Paragraph("Qty", heading),
        Paragraph("Rate", heading),
        Paragraph("Amount (in Rs)", heading),
    ]]

    for index, item in enumerate(invoice.items, 1):
        rows.append([
            str(index),
            Paragraph(_text(item.description), item_text),
            Paragraph(_text(item.unit), styles["compact"]),
            _quantity(item.quantity),
            money(item.unit_price),
            money(item.taxable),
        ])

    totals_start = len(rows)
    rows.append([
        "",
        Paragraph("<b>Total</b>", styles["right_bold"]),
        "",
        "",
        "",
        Paragraph(money(invoice.subtotal), bold_amount),
    ])
    rate_totals = _item_tax_totals(invoice.items)
    for rate, values in sorted(rate_totals.items()):
        if interstate:
            rows.append([
                "",
                Paragraph(f"<b>IGST @ {_rate(rate)}</b>", styles["right_bold"]),
                "",
                "",
                "",
                Paragraph(money(values["igst"]), bold_amount),
            ])
        else:
            rows.extend([
                [
                    "",
                    Paragraph(f"<b>CGST @ {_rate(rate / Decimal('2'))}</b>", styles["right_bold"]),
                    "",
                    "",
                    "",
                    Paragraph(money(values["cgst"]), bold_amount),
                ],
                [
                    "",
                    Paragraph(f"<b>SGST @ {_rate(rate / Decimal('2'))}</b>", styles["right_bold"]),
                    "",
                    "",
                    "",
                    Paragraph(money(values["sgst"]), bold_amount),
                ],
            ])

    rows.append([
        "",
        Paragraph("<b>Total Amount (in Rs)</b>", styles["right_bold"]),
        "",
        "",
        "",
        Paragraph(money(invoice.grand_total), bold_amount),
    ])
    final_row = len(rows) - 1
    table = _invoice_table(
        rows,
        (8, 40, 12, 12, 13, 15),
        long=True,
        repeatRows=1,
    )
    commands = [
        ("LINEBELOW", (0, 0), (-1, 0), _RULE, _BLACK),
        ("LINEABOVE", (0, totals_start), (-1, totals_start), _RULE, _BLACK),
        ("LINEBELOW", (0, final_row), (-1, final_row), _RULE, _BLACK),
        ("LINEBEFORE", (0, 0), (0, -1), _RULE, _BLACK),
        ("LINEAFTER", (-1, 0), (-1, -1), _RULE, _BLACK),
        *[
            ("LINEAFTER", (column, 0), (column, -1), _RULE, _BLACK)
            for column in range(5)
        ],
        ("FONTNAME", (0, 1), (-1, totals_start - 1), "InvoiceCalibri"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("ALIGN", (0, 0), (-1, 0), "CENTER"),
        ("ALIGN", (0, 1), (0, -1), "CENTER"),
        ("ALIGN", (1, 1), (1, -1), "LEFT"),
        ("ALIGN", (2, 1), (3, -1), "CENTER"),
        ("ALIGN", (4, 1), (5, -1), "RIGHT"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        *_cell_padding(left=3, right=3, top=3, bottom=3),
    ]
    if final_row >= totals_start:
        commands.append(("FONTNAME", (0, totals_start), (-1, -1), "InvoiceCalibri-Bold"))
    table.setStyle(TableStyle(commands))
    return table


def _gst_summary(invoice, styles, interstate):
    grouped = {}
    for item in invoice.items:
        hsn = str(item.hsn_sac or "").strip() or "-"
        rate = _decimal(item.gst_rate)
        values = grouped.setdefault(
            (hsn, rate),
            {
                "taxable": Decimal("0"),
                "cgst": Decimal("0"),
                "sgst": Decimal("0"),
                "igst": Decimal("0"),
            },
        )
        for field in ("taxable", "cgst", "sgst", "igst"):
            values[field] += _decimal(getattr(item, field))

    heading = styles["table_heading"]
    rows = []
    spans = []
    if interstate:
        rows.extend([
            [
                Paragraph("HSN/SAC", heading),
                Paragraph("Taxable Value (in Rs)", heading),
                Paragraph("Integrated Tax", heading),
                "",
                Paragraph("Total Tax Amount (in Rs)", heading),
            ],
            ["", "", Paragraph("Rate", heading), Paragraph("Amount (in Rs)", heading), ""],
        ])
        spans = [
            ("SPAN", (0, 0), (0, 1)),
            ("SPAN", (1, 0), (1, 1)),
            ("SPAN", (2, 0), (3, 0)),
            ("SPAN", (4, 0), (4, 1)),
        ]
        widths = (15, 25, 14, 20, 26)
    else:
        rows.extend([
            [
                Paragraph("HSN/SAC", heading),
                Paragraph("Taxable Value (in Rs)", heading),
                Paragraph("Central Tax", heading),
                "",
                Paragraph("State Tax", heading),
                "",
                Paragraph("Total Tax Amount (in Rs)", heading),
            ],
            [
                "",
                "",
                Paragraph("Rate", heading),
                Paragraph("Amount (in Rs)", heading),
                Paragraph("Rate", heading),
                Paragraph("Amount (in Rs)", heading),
                "",
            ],
        ])
        spans = [
            ("SPAN", (0, 0), (0, 1)),
            ("SPAN", (1, 0), (1, 1)),
            ("SPAN", (2, 0), (3, 0)),
            ("SPAN", (4, 0), (5, 0)),
            ("SPAN", (6, 0), (6, 1)),
        ]
        widths = (11, 20, 10, 14, 10, 14, 21)

    for (hsn, rate), values in sorted(grouped.items(), key=lambda entry: (entry[0][0], entry[0][1])):
        total_tax = values["cgst"] + values["sgst"] + values["igst"]
        if interstate:
            rows.append([
                _text(hsn),
                money(values["taxable"]),
                _rate(rate),
                money(values["igst"]),
                money(total_tax),
            ])
        else:
            rows.append([
                _text(hsn),
                money(values["taxable"]),
                _rate(rate / Decimal("2")),
                money(values["cgst"]),
                _rate(rate / Decimal("2")),
                money(values["sgst"]),
                money(total_tax),
            ])

    tax_rates = sorted({_decimal(item.gst_rate) for item in invoice.items})
    rate_text = ", ".join(_rate(rate) for rate in tax_rates)
    tax_type = "IGST" if interstate else "GST"
    rate_label = f"{rate_text} {tax_type}" if len(tax_rates) == 1 else f"({rate_text}) {tax_type}"
    label = f"Total Tax Amount {rate_label} (in Rs)"
    total_tax_row = len(rows)
    column_count = 5 if interstate else 7
    label_end = column_count - 2
    amount_column = column_count - 1
    rows.append([
        Paragraph(f"<b>{_text(label)}</b>", styles["right_bold"]),
        *([""] * (column_count - 2)),
        Paragraph(money(invoice.total_gst), styles["bold_amount"]),
    ])
    grand_total_row = len(rows)
    rows.append([
        Paragraph("<b>Grand Total (in Rs)</b>", styles["right_bold"]),
        *([""] * (column_count - 2)),
        Paragraph(money(invoice.grand_total), styles["bold_amount"]),
    ])

    table = _invoice_table(
        rows,
        widths,
        long=True,
        repeatRows=2,
    )
    commands = [
        ("INNERGRID", (0, 0), (-1, -1), _RULE, _BLACK),
        ("LINEBEFORE", (0, 0), (0, -1), _RULE, _BLACK),
        ("LINEAFTER", (-1, 0), (-1, -1), _RULE, _BLACK),
        ("LINEBELOW", (0, -1), (-1, -1), _RULE, _BLACK),
        ("FONTNAME", (0, 2), (-1, -1), "InvoiceCalibri"),
        ("FONTSIZE", (0, 0), (-1, -1), 7.5),
        ("ALIGN", (0, 0), (-1, 1), "CENTER"),
        ("ALIGN", (0, 2), (0, -1), "CENTER"),
        ("ALIGN", (1, 2), (-1, -1), "RIGHT"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        *spans,
        ("SPAN", (0, total_tax_row), (label_end, total_tax_row)),
        ("SPAN", (0, grand_total_row), (label_end, grand_total_row)),
        ("FONTNAME", (0, total_tax_row), (-1, -1), "InvoiceCalibri-Bold"),
        ("ALIGN", (0, total_tax_row), (label_end, -1), "RIGHT"),
        ("ALIGN", (amount_column, total_tax_row), (amount_column, -1), "RIGHT"),
        *_cell_padding(left=3, right=3, top=3, bottom=3),
    ]
    table.setStyle(TableStyle(commands))
    return table


def _amount_words_row(invoice, styles, heading):
    table = _invoice_table(
        [[
            Paragraph(f"<b>{_text(heading)}</b>", styles["label"]),
            Paragraph(_text(amount_to_words(invoice.grand_total)), styles["body"]),
        ]],
        (48, 52),
    )
    table.setStyle(TableStyle([
        ("LINEBEFORE", (0, 0), (0, 0), _RULE, _BLACK),
        ("LINEBEFORE", (1, 0), (1, 0), _RULE, _BLACK),
        ("LINEAFTER", (1, 0), (1, 0), _RULE, _BLACK),
        ("LINEBELOW", (0, 0), (-1, 0), _RULE, _BLACK),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        *_cell_padding(left=4, right=4, top=4, bottom=4),
    ]))
    return table


def _signature_flowable(invoice, signature_image):
    if signature_image == "default":
        image_source = DEFAULT_SIGNATURE_PATH
    elif signature_image:
        image_bytes, _ = decode_signature_data_url(signature_image)
        image_source = BytesIO(image_bytes)
    else:
        image_source = signature_storage_path(
            getattr(invoice, "signature_path", None)
        )

    if image_source is None:
        return None
    if isinstance(image_source, Path) and not image_source.is_file():
        raise FileNotFoundError(
            f"Invoice signature asset is missing: {image_source}"
        )

    signature = Image(
        image_source,
        width=40 * mm,
        height=13 * mm,
        kind="proportional",
    )
    signature.hAlign = "RIGHT"
    return signature


def _declaration_and_authorisation(company, styles, invoice, signature_image):
    declarations = getattr(company, "declarations", None)
    if declarations is None:
        declarations = default_declarations()
    selected_declarations = [
        _text(item.get("text", "").strip())
        for item in declarations
        if item.get("selected") and str(item.get("text", "")).strip()
    ]
    declaration_text = "<b>Declaration</b>"
    if selected_declarations:
        declaration_text += "<br/>" + "<br/>".join(
            f"{index}. {text}"
            for index, text in enumerate(selected_declarations, start=1)
        )
    declaration = Paragraph(declaration_text, styles["compact"])

    bank_name = _text(company.bank_name)
    account_name = _text(company.account_holder)
    account_number = _text(company.account_number)
    branch_and_ifsc = " / ".join(
        value for value in (_text(company.branch), _text(company.ifsc)) if value
    )
    bank_lines = [
        "<b>Company's Bank Details</b>",
        f"<b>A/c Name:</b> {account_name}",
        f"<b>Bank Name:</b> {bank_name}",
        f"<b>A/c No.:</b> {account_number}",
        f"<b>Branch &amp; IFS Code:</b> {branch_and_ifsc}",
    ]
    bank_details = Paragraph("<br/>".join(bank_lines), styles["compact"])

    signature = _signature_flowable(invoice, signature_image)
    signature_slot_height = 13 * mm
    signature_vertical_padding = 1
    signature_slot = (
        signature
        if signature is not None
        else Spacer(1, signature_slot_height)
    )
    authorisation = Table(
        [[Paragraph(
            f"<b>For {_text(_company_name(company.name))}</b>",
            styles["signatory"],
        )], [signature_slot], [Paragraph(
            "<b>Authorized Signatory</b>",
            styles["signatory"],
        )]],
        colWidths=[RIGHT_COLUMN_WIDTH - 2 * CELL_PADDING],
        rowHeights=[
            None,
            signature_slot_height + 2 * signature_vertical_padding,
            None,
        ],
        spaceBefore=0,
        spaceAfter=0,
    )
    authorisation.setStyle(TableStyle([
        ("ALIGN", (0, 0), (-1, -1), "RIGHT"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), signature_vertical_padding),
        ("BOTTOMPADDING", (0, 0), (-1, -1), signature_vertical_padding),
    ]))

    table = _invoice_table(
        [[declaration, bank_details], ["", authorisation]],
        (48, 52),
    )
    table.setStyle(TableStyle([
        ("SPAN", (0, 0), (0, 1)),
        ("LINEBEFORE", (0, 0), (0, -1), _RULE, _BLACK),
        ("LINEBEFORE", (1, 0), (1, -1), _RULE, _BLACK),
        ("LINEAFTER", (-1, 0), (-1, -1), _RULE, _BLACK),
        ("LINEBELOW", (1, 0), (1, 0), _RULE, _BLACK),
        ("LINEBELOW", (0, -1), (-1, -1), _RULE, _BLACK),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (0, 0), 4),
        ("RIGHTPADDING", (0, 0), (0, 0), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    return table


def build_invoice_pdf(invoice, signature_image=None):
    _register_fonts()
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=LEFT_MARGIN,
        rightMargin=RIGHT_MARGIN,
        topMargin=9 * mm,
        bottomMargin=14 * mm,
        title=f"Invoice {invoice.invoice_number}",
    )

    base = getSampleStyleSheet()["Normal"]
    body = _style(
        "InvoiceBody",
        base,
        fontName="InvoiceCalibri",
        fontSize=8,
        leading=9.4,
        alignment=TA_LEFT,
        textColor=_BLACK,
        spaceBefore=0,
        spaceAfter=0,
    )
    compact = _style(
        "InvoiceCompact",
        body,
        fontSize=7.4,
        leading=8.6,
    )
    styles = {
        "body": body,
        "compact": compact,
        "left_block": _style(
            "InvoiceLeftBlock",
            compact,
            fontSize=7.4,
            leading=9,
            wordWrap="CJK",
        ),
        "metadata_label": _style(
            "InvoiceMetadataLabel",
            compact,
            fontName="InvoiceCalibri-Bold",
            fontSize=7.1,
            leading=8.2,
            wordWrap="CJK",
        ),
        "metadata_value": _style(
            "InvoiceMetadataValue",
            compact,
            fontSize=7.2,
            leading=8.2,
            wordWrap="CJK",
        ),
        "table_heading": _style(
            "InvoiceTableHeading",
            compact,
            fontName="InvoiceCalibri-Bold",
            fontSize=8,
            leading=9,
            alignment=TA_CENTER,
        ),
        "item_text": _style(
            "InvoiceItemText",
            body,
            fontSize=8,
            leading=9,
            wordWrap="CJK",
        ),
        "amount": _style(
            "InvoiceAmount",
            body,
            alignment=TA_RIGHT,
        ),
        "bold_amount": _style(
            "InvoiceBoldAmount",
            body,
            fontName="InvoiceCalibri-Bold",
            alignment=TA_RIGHT,
        ),
        "right_bold": _style(
            "InvoiceRightBold",
            body,
            fontName="InvoiceCalibri-Bold",
            alignment=TA_RIGHT,
            wordWrap="CJK",
        ),
        "label": _style(
            "InvoiceLabel",
            body,
            fontName="InvoiceCalibri-Bold",
        ),
        "signatory": _style(
            "InvoiceSignatory",
            compact,
            alignment=TA_RIGHT,
        ),
    }
    title = _style(
        "InvoiceTitle",
        base,
        fontName="InvoiceCalibri-Bold",
        fontSize=14,
        leading=16,
        alignment=TA_CENTER,
        textColor=_BLACK,
        spaceBefore=0,
        spaceAfter=2,
    )
    disclaimer = _style(
        "InvoiceDraftNotice",
        base,
        fontName="InvoiceCalibri-Bold",
        fontSize=7.5,
        leading=9,
        alignment=TA_CENTER,
        textColor=_BLACK,
        spaceBefore=0,
        spaceAfter=2,
    )

    company = _invoice_company(invoice)
    company.declarations = invoice.declarations
    interstate = (
        str(company.state_code).strip()
        != str(invoice.place_state_code).strip()
    )
    story = [Paragraph("INVOICE", title)]
    if str(invoice.status or "").strip().casefold() in {"draft", "sample"}:
        story.append(Paragraph("SAMPLE DOCUMENT - NOT A VALID TAX INVOICE", disclaimer))

    story.append(_upper_information_table(invoice, company, styles))
    story.append(_product_table(invoice, styles, interstate))
    story.append(_amount_words_row(
        invoice,
        styles,
        "Amount Chargeable (in words):",
    ))
    story.append(_gst_summary(invoice, styles, interstate))
    story.append(_amount_words_row(
        invoice,
        styles,
        "Total Amount (in words):",
    ))
    story.append(
        _declaration_and_authorisation(
            company,
            styles,
            invoice,
            signature_image,
        )
    )

    doc.build(story, onFirstPage=_draw_footer, onLaterPages=_draw_footer)
    return buffer.getvalue()
