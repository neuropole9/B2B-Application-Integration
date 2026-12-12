
from typing import Literal

from pydantic import BaseModel, Field, model_validator


TemplateId = Literal[
    "classic",
    "corporate",
    "modern",
    "compact",
]

DEFAULT_COMPANY_FOOTER_ADDRESS = (
    "East Avenue, Ayyappa Society Rd, Madhapur, Hyderabad | "
    "www.alphanumericinnovations.com | sales@aniplgroup.com"
)

QuotationColumnKind = Literal[
    "serial",
    "modelNumber",
    "image",
    "description",
    "unit",
    "quantity",
    "unitPrice",
    "gstRate",
    "amount",
    "customText",
    "customNumber",
    "customCurrency",
]

CalculationRole = Literal["unitCost", "totalCost"]


class CompanyDetails(BaseModel):
    name: str = ""
    address: str = ""
    phone: str = ""
    email: str = ""
    gstNo: str = ""
    website: str = ""
    logoDataUrl: str = ""
    footerLine1: str = ""
    footerLine2: str = DEFAULT_COMPANY_FOOTER_ADDRESS

    signatureImageDataUrl: str = ""

    accountName: str = ""
    accountDetails: str = ""
    ifscCode: str = ""
    bankName: str = ""


class CustomerDetails(BaseModel):
    name: str = ""
    company: str = ""
    address: str = ""
    phone: str = ""
    email: str = ""
    gstNo: str = ""


class QuoteDetails(BaseModel):
    quoteNumber: str = ""
    quoteDate: str = ""
    validUntil: str = ""
    reference: str = ""
    siteLocation: str = ""
    projectName: str = ""
    mepDetails: str = ""
    quoteDetails: str = ""


class ProjectDetails(BaseModel):
    panel: str = ""
    projectType: str = ""
    cabinet: str = ""
    module: str = ""
    screenSize: str = ""
    moduleSize: str = ""
    height: str = ""
    width: str = ""
    quantity: str = ""
    moduleDot: str = ""


class AbstractColumn(BaseModel):
    id: str
    label: str
    visible: bool = True


class QuotationAbstractLine(BaseModel):
    customValues: dict[str, str] = Field(
        default_factory=dict
    )
    id: str
    description: str = ""
    price: float = 0
    priceIsManual: bool | None = None


class QuotationColumn(BaseModel):
    id: str
    label: str
    kind: QuotationColumnKind
    visible: bool = True
    calculationType: Literal["unitCostQty"] | None = None
    calculationRole: CalculationRole | None = None
    linkedColumnId: str | None = None
    includeInAmount: bool = False


class QuotationTerm(BaseModel):
    id: str
    text: str = ""
    selected: bool = True
    isCustom: bool = False


class ProductLine(BaseModel):
    id: str

    modelNumber: str = ""

    # Retained for compatibility with older quotations.
    imageDataUrl: str = ""

    # Links products to their abstract Part.
    abstractItemId: str = ""

    description: str = ""
    unit: str = "Nos"
    quantity: float = 0
    unitPrice: float = 0
    gstRate: float = 0

    # None means the amount is calculated automatically.
    # A number means the user manually entered the amount.
    amount: float | None = Field(
        default=None,
        ge=0,
    )

    customValues: dict[
        str,
        str | int | float,
    ] = Field(
        default_factory=dict
    )


class QuotationTheme(BaseModel):
    primaryColor: str = "#111111"
    secondaryColor: str = "#f5f5f5"


class QuotationData(BaseModel):
    gstEnabled: bool = False
    boqHeading: str = "Products BOQ"
    includeRateInAmount: bool = True

    templateId: TemplateId = "classic"

    theme: QuotationTheme = Field(
        default_factory=QuotationTheme
    )

    columns: list[QuotationColumn] = Field(
        default_factory=list
    )
    partColumns: dict[str, list[QuotationColumn]] = Field(
        default_factory=dict
    )
    partIncludeRateInAmount: dict[str, bool] = Field(
        default_factory=dict
    )

    company: CompanyDetails = Field(
        default_factory=CompanyDetails
    )

    customer: CustomerDetails = Field(
        default_factory=CustomerDetails
    )

    quote: QuoteDetails = Field(
        default_factory=QuoteDetails
    )

    project: ProjectDetails = Field(
        default_factory=ProjectDetails
    )

    abstractColumns: list[AbstractColumn] = Field(
        default_factory=list
    )

    abstractItems: list[
        QuotationAbstractLine
    ] = Field(
        default_factory=list
    )

    products: list[ProductLine] = Field(
        default_factory=list
    )

    notes: str = ""

    terms: list[QuotationTerm] = Field(
        default_factory=list
    )

    # Compatibility with previously saved quotation data.
    termsAndConditions: str = ""

    @model_validator(mode="after")
    def normalize_numeric_custom_values(self):
        from .calculations import (
            _decimal,
            abstract_part_base,
            calculated_column_value,
        )

        for product in self.products:
            part_ids = [item.id for item in self.abstractItems]
            part_id = (product.abstractItemId or "").strip()
            if part_id not in part_ids:
                part_id = part_ids[0] if part_ids else ""
            columns = self.partColumns.get(
                part_id,
                self.columns,
            )
            for column in columns:
                if column.calculationRole == "totalCost":
                    continue
                if column.kind not in {"customNumber", "customCurrency"}:
                    continue
                value = product.customValues.get(column.id)
                if value is None or (isinstance(value, str) and not value.strip()):
                    continue
                try:
                    product.customValues[column.id] = float(_decimal(value))
                except ValueError as error:
                    raise ValueError(
                        f"Invalid number in {column.label or column.id} "
                        f"for product {product.id}: {value}"
                    ) from error

            for column in columns:
                if column.calculationType == "unitCostQty" and column.calculationRole == "totalCost":
                    product.customValues[column.id] = float(
                        calculated_column_value(product, column, columns)
                    )

        part_ids = [item.id for item in self.abstractItems]
        for item in self.abstractItems:
            if item.priceIsManual is True or (
                item.priceIsManual is None and item.price > 0
            ):
                item.priceIsManual = True
                continue
            item.price = abstract_part_base(
                self.products,
                item.id,
                part_ids,
                self.partColumns,
                self.columns,
                self.partIncludeRateInAmount,
                self.includeRateInAmount,
            )
            item.priceIsManual = False

        return self
