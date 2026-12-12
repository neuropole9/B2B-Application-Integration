import re
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any

from fastapi import HTTPException

MONEY = Decimal("0.01")
NUMBER = re.compile(r"^-?\d+(?:\.\d+)?$")


def _decimal(value: Any) -> Decimal | None:
    if not isinstance(value, (str, int, float, Decimal)):
        return None
    cleaned = str(value).replace(",", "").strip()
    if not cleaned or not NUMBER.fullmatch(cleaned):
        return None
    try:
        return Decimal(cleaned)
    except InvalidOperation:
        return None


def _money(value: Decimal) -> Decimal:
    return value.quantize(MONEY, rounding=ROUND_HALF_UP)


def _is_special(value: Any) -> bool:
    return str(value or "").strip().lower() in {"included", "client scope", "client-scope"}


def validate_and_calculate(quotation: dict[str, Any]) -> dict[str, Any]:
    columns = quotation.get("columns")
    rows = quotation.get("rows")
    financial = quotation.get("financialConfig")
    if not isinstance(columns, list) or not isinstance(rows, list) or not isinstance(financial, dict):
        raise HTTPException(status_code=422, detail="Invalid quotation table or financial settings.")
    if len(rows) > 10:
        raise HTTPException(status_code=422, detail="Quotation Abstract cannot exceed 10 data rows.")
    if len(columns) > 8:
        raise HTTPException(status_code=422, detail="Quotation Abstract cannot exceed 8 columns.")
    width_total = Decimal(0)
    for column in columns:
        if not isinstance(column, dict) or not isinstance(column.get("id"), str):
            raise HTTPException(status_code=422, detail="Quotation column definition is invalid.")
        width = _decimal(column.get("width"))
        if width is None or width < 0:
            raise HTTPException(status_code=422, detail="Quotation column width is invalid.")
        width_total += width
    if width_total > 100:
        raise HTTPException(status_code=422, detail="Column widths exceed the printable area.")
    if not quotation.get("customerId"):
        raise HTTPException(status_code=422, detail="Customer is required.")
    for field, message in (
        ("quoteNumber", "Quote number is required."),
        ("date", "Date is required."),
        ("panel", "Panel/product name is required."),
        ("projectType", "Project type is required."),
    ):
        if not str(quotation.get(field, "")).strip():
            raise HTTPException(status_code=422, detail=message)

    quantity_column = next((item for item in columns if item.get("role") == "quantity"), None)
    rate_column = next((item for item in columns if item.get("role") == "rate"), None)
    description_column = next((item for item in columns if item.get("role") == "description"), None)
    subtotal = Decimal(0)
    incomplete: list[str] = []

    for index, row in enumerate(rows):
        cells = row.get("cells") if isinstance(row, dict) else None
        if not isinstance(cells, dict):
            raise HTTPException(status_code=422, detail=f"Quotation row {index + 1} is invalid.")
        def cell_value(column: dict[str, Any] | None) -> Any:
            if column is None:
                return ""
            cell = cells.get(column["id"], {})
            if not isinstance(cell, dict):
                raise HTTPException(status_code=422, detail=f"Quotation row {index + 1} contains an invalid cell.")
            value = cell.get("value", "")
            if not isinstance(value, (str, int, float)):
                raise HTTPException(status_code=422, detail=f"Quotation row {index + 1} contains an invalid cell value.")
            return value

        quantity_raw = cell_value(quantity_column)
        rate_raw = cell_value(rate_column)
        description = cell_value(description_column)

        quantity = _decimal(quantity_raw)
        rate = _decimal(rate_raw)
        amount = Decimal(0) if _is_special(quantity_raw) or _is_special(rate_raw) else None
        if amount is None and quantity is not None and rate is not None:
            if quantity < 0 or rate < 0:
                raise HTTPException(status_code=422, detail=f"Row {index + 1} has negative pricing.")
            amount = _money(quantity * rate)
        elif amount is None:
            for label, raw in (("quantity", quantity_raw), ("rate", rate_raw)):
                if raw and not _is_special(raw) and (_decimal(raw) is None or _decimal(raw) < 0):
                    raise HTTPException(status_code=422, detail=f"Row {index + 1} has invalid {label}.")
        if amount is None:
            if not financial.get("allowUnpricedProposal") and not _is_special(rate_raw):
                incomplete.append(str(description or f"Row {index + 1}"))
        else:
            subtotal += amount

    if incomplete:
        raise HTTPException(status_code=422, detail=f"Incomplete pricing: {', '.join(incomplete)}.")

    discount = _decimal(financial.get("discountAmount")) or Decimal(0)
    if discount < 0:
        raise HTTPException(status_code=422, detail="Discount cannot be negative.")
    taxable = max(subtotal - discount, Decimal(0))
    taxes = []
    if financial.get("taxesEnabled"):
        tax_lines = financial.get("taxes", [])
        if not isinstance(tax_lines, list):
            raise HTTPException(status_code=422, detail="Invalid tax configuration.")
        for tax in tax_lines:
            if not isinstance(tax, dict):
                raise HTTPException(status_code=422, detail="Invalid tax configuration.")
            rate = _decimal(tax.get("ratePercent")) or Decimal(0)
            if rate < 0:
                raise HTTPException(status_code=422, detail="Tax rates cannot be negative.")
            taxes.append({
                "label": str(tax.get("label") or ""),
                "amount": str(_money(taxable * rate / Decimal(100))),
            })
    grand_total = taxable + sum((Decimal(tax["amount"]) for tax in taxes), Decimal(0))
    return {
        "subtotal": str(_money(subtotal)),
        "discount": str(_money(discount)),
        "taxable": str(_money(taxable)),
        "taxes": taxes,
        "grandTotal": str(_money(grand_total)),
        "incompletePricing": [],
    }
