
from decimal import Decimal, InvalidOperation
import re

from .schemas import ProductLine

_INDIAN_GROUPED_NUMBER = re.compile(
    r"^-?(?:\d{1,3}(?:,\d{2})*,\d{3}|\d{1,3}(?:,\d{3})+)(?:\.\d+)?$"
)


def _decimal(value: object) -> Decimal:
    if value is None or (isinstance(value, str) and not value.strip()):
        return Decimal(0)
    text = str(value).strip()
    if "," in text:
        if not _INDIAN_GROUPED_NUMBER.fullmatch(text):
            raise ValueError(f"Invalid numeric value: {text}")
        text = text.replace(",", "")
    try:
        parsed = Decimal(text)
    except InvalidOperation as error:
        raise ValueError(f"Invalid numeric value: {text}") from error
    if not parsed.is_finite():
        raise ValueError(f"Invalid numeric value: {text}")
    return max(Decimal(0), parsed)


def calculated_column_value(product: ProductLine, column, columns) -> Decimal:
    if (
        column.calculationType != "unitCostQty"
        or column.calculationRole != "totalCost"
    ):
        return Decimal(0)
    unit_column = next(
        (
            candidate
            for candidate in columns
            if candidate.id == column.linkedColumnId
            and candidate.calculationType == "unitCostQty"
            and candidate.calculationRole == "unitCost"
            and candidate.linkedColumnId == column.id
        ),
        None,
    )
    if unit_column is None:
        return Decimal(0)
    return _decimal(product.customValues.get(unit_column.id)) * _decimal(
        product.quantity
    )


def line_base(
    product: ProductLine,
    columns=None,
    include_rate_in_amount: bool = True,
) -> float:
    """
    Calculate the product line amount.

    If the user manually entered an amount,
    use that amount.

    Otherwise:
        Amount = Quantity * Unit Price
    """

    manual_amount = getattr(product, "amount", None)

    if manual_amount is not None:
        return float(_decimal(manual_amount))

    applicable_columns = columns or []
    total = (
        _decimal(product.quantity) * _decimal(product.unitPrice)
        if include_rate_in_amount
        else Decimal(0)
    )
    for column in applicable_columns:
        if not column.includeInAmount:
            continue
        if column.calculationType == "unitCostQty":
            total += calculated_column_value(
                product,
                column,
                applicable_columns,
            )
        elif column.kind in {"customNumber", "customCurrency"}:
            total += _decimal(product.customValues.get(column.id))
    return float(total)


def product_part_id(product: ProductLine, part_ids: list[str]) -> str:
    requested = (product.abstractItemId or "").strip()
    if requested and requested in part_ids:
        return requested
    return part_ids[0] if part_ids else "__default_part__"


def abstract_part_base(
    products: list[ProductLine],
    part_id: str,
    part_ids: list[str],
    part_columns,
    default_columns,
    part_include_rate_in_amount,
    default_include_rate_in_amount: bool,
) -> float:
    total = 0.0
    for product in products:
        product_part = product_part_id(product, part_ids)
        if product_part != part_id:
            continue
        total += line_base(
            product,
            part_columns.get(product_part, default_columns),
            part_include_rate_in_amount.get(
                product_part,
                default_include_rate_in_amount,
            ),
        )
    return total


def line_tax(product: ProductLine, columns=None, include_rate_in_amount=True) -> float:
    """
    Calculate GST for one product.
    """

    return (
        line_base(product, columns, include_rate_in_amount)
        * max(0.0, product.gstRate)
        / 100.0
    )


def calculate_totals(
    products: list[ProductLine],
    columns=None,
    include_rate_in_amount: bool = True,
) -> dict:
    """
    Calculate subtotal, GST by rate,
    total GST, and grand total.
    """

    subtotal = sum(
        line_base(product, columns, include_rate_in_amount)
        for product in products
    )

    gst_by_rate: dict[float, float] = {}

    for product in products:
        if product.gstRate > 0:
            rate = product.gstRate

            gst_by_rate[rate] = (
                gst_by_rate.get(rate, 0.0)
                + line_tax(product, columns, include_rate_in_amount)
            )

    gst_total = sum(gst_by_rate.values())

    return {
        "subtotal": subtotal,
        "gst_by_rate": gst_by_rate,
        "gst_total": gst_total,
        "grand_total": subtotal + gst_total,
    }
