
from datetime import date
from decimal import Decimal
from typing import Dict, List, Literal, Optional

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    model_validator,
)


class LightingSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")


ClientFieldKey = Literal[
    "name",
    "phone",
    "email",
    "address",
    "project_name",
    "site_location",
    "custom",
]

QuotationFieldKey = Literal[
    "quotation_number",
    "quotation_date",
    "quotation_type",
    "custom",
]


class LightingClientField(LightingSchema):
    id: str = Field(min_length=1, max_length=100)
    label: str = Field(min_length=1, max_length=150)
    field: ClientFieldKey
    value: str = Field(default="", max_length=2000)
    order: int = Field(default=0, ge=0)


class LightingQuotationField(LightingSchema):
    id: str = Field(min_length=1, max_length=100)
    label: str = Field(min_length=1, max_length=150)
    field: QuotationFieldKey
    value: str = Field(default="", max_length=2000)
    order: int = Field(default=0, ge=0)


class LightingCustomer(LightingSchema):
    name: str = Field(default="", max_length=200)
    phone: str = Field(default="", max_length=30)
    email: str = Field(default="", max_length=254)
    address: str = Field(default="", max_length=1000)
    project_name: str = Field(default="", max_length=250)
    site_location: str = Field(default="", max_length=500)

    # Existing editable client fields.
    fields: Optional[List[LightingClientField]] = Field(
        default=None,
        max_length=50,
    )

    # Editable quotation fields stored within existing
    # customer JSON, avoiding a database migration.
    quotation_fields: Optional[
        List[LightingQuotationField]
    ] = Field(
        default=None,
        max_length=50,
    )

    @model_validator(mode="after")
    def validate_field_groups(self):
        if self.fields is not None:
            ids = set()
            fields = set()
            orders = set()

            for item in self.fields:
                if not item.label.strip():
                    raise ValueError(
                        "Client field heading cannot be empty."
                    )

                if item.id in ids or item.order in orders:
                    raise ValueError(
                        "Duplicate client field ID or order."
                    )

                ids.add(item.id)
                orders.add(item.order)

                if item.field != "custom":
                    if item.field in fields:
                        raise ValueError(
                            "Duplicate standard client field."
                        )
                    fields.add(item.field)

            if "name" not in fields:
                raise ValueError(
                    "Customer Name is required."
                )

        if self.quotation_fields is not None:
            ids = set()
            fields = set()
            orders = set()

            for item in self.quotation_fields:
                if not item.label.strip():
                    raise ValueError(
                        "Quotation field heading cannot be empty."
                    )

                if item.id in ids or item.order in orders:
                    raise ValueError(
                        "Duplicate quotation field ID or order."
                    )

                ids.add(item.id)
                orders.add(item.order)

                if item.field != "custom":
                    if item.field in fields:
                        raise ValueError(
                            "Duplicate standard quotation field."
                        )
                    fields.add(item.field)

            if not {
                "quotation_number",
                "quotation_date",
            }.issubset(fields):
                raise ValueError(
                    "Quotation Number and Date are required."
                )

        return self


class LightingSpecification(LightingSchema):
    id: str = Field(min_length=1, max_length=100)
    heading: str = Field(max_length=150)
    value: str = Field(max_length=2000)


BoqField = Literal[
    "serial",
    "product",
    "model",
    "qty",
    "price",
    "amount",
    "custom",
]


class LightingBoqColumn(LightingSchema):
    id: str = Field(min_length=1, max_length=100)
    label: str = Field(min_length=1, max_length=100)
    field: BoqField


def default_boq_columns():
    return [
        LightingBoqColumn(
            id="serial", label="S.No", field="serial"
        ),
        LightingBoqColumn(
            id="product", label="Product", field="product"
        ),
        LightingBoqColumn(
            id="qty", label="Qty", field="qty"
        ),
        LightingBoqColumn(
            id="price", label="Price", field="price"
        ),
        LightingBoqColumn(
            id="amount", label="Amount", field="amount"
        ),
    ]


class LightingProduct(LightingSchema):
    id: str = Field(min_length=1, max_length=100)
    model_number: str = Field(default="", max_length=150)
    product_name: str = Field(default="", max_length=255)

    image_1: Optional[str] = Field(
        default=None, max_length=500
    )
    image_2: Optional[str] = Field(
        default=None, max_length=500
    )

    specifications: List[LightingSpecification] = Field(
        default_factory=list,
        max_length=100,
    )

    quantity: int = Field(default=1, ge=1, le=100000)

    unit_price: Decimal = Field(
        default=Decimal("0.00"),
        ge=0,
        le=Decimal("9999999999.99"),
        max_digits=12,
        decimal_places=2,
    )

    total: Decimal = Field(
        default=Decimal("0.00")
    )
    display_order: int = Field(
        default=1, ge=1
    )

    boq_values: Dict[str, str] = Field(
        default_factory=dict,
        max_length=15,
    )

    @model_validator(mode="after")
    def validate_boq_values(self):
        for key, value in self.boq_values.items():
            if (
                not key.startswith("custom_")
                or len(key) > 100
            ):
                raise ValueError(
                    "Invalid custom BOQ value identifier"
                )

            if (
                not isinstance(value, str)
                or len(value) > 500
            ):
                raise ValueError(
                    "Custom BOQ values must be short text"
                )

        return self


class LightingCommercial(LightingSchema):
    subtotal: Decimal = Decimal("0.00")

    discount_amount: Decimal = Field(
        default=Decimal("0.00"),
        ge=0,
        le=Decimal("999999999999.99"),
    )

    gst_enabled: bool = False
    gst_percent: Decimal = Decimal("18.00")
    gst_amount: Decimal = Decimal("0.00")
    grand_total: Decimal = Decimal("0.00")

    boq_columns: List[LightingBoqColumn] = Field(
        default_factory=default_boq_columns,
        min_length=1,
        max_length=15,
    )

    @model_validator(mode="after")
    def validate_columns(self):
        ids = set()
        standard_fields = set()

        for column in self.boq_columns:
            if not column.label.strip():
                raise ValueError(
                    "BOQ column headings cannot be empty"
                )

            if column.id in ids:
                raise ValueError(
                    "Duplicate BOQ column ID"
                )

            ids.add(column.id)

            if column.field == "custom":
                if not column.id.startswith("custom_"):
                    raise ValueError(
                        "Invalid custom column ID"
                    )
            else:
                if column.id != column.field:
                    raise ValueError(
                        "Invalid standard column ID"
                    )

                if column.field in standard_fields:
                    raise ValueError(
                        "Duplicate standard BOQ field"
                    )

                standard_fields.add(column.field)

        return self


class LightingBankDetails(LightingSchema):
    account_name: str = Field(default="", max_length=200)
    account_number: str = Field(default="", max_length=100)
    bank_name: str = Field(default="", max_length=200)
    branch: str = Field(default="", max_length=200)
    ifsc: str = Field(default="", max_length=30)


class LightingTerm(LightingSchema):
    id: str = Field(min_length=1, max_length=100)
    text: str = Field(default="", max_length=5000)
    selected: bool = True
    order: int = Field(default=0, ge=0)


class LightingQuotationPayload(LightingSchema):
    quotation_number: str = Field(
        min_length=1,
        max_length=120,
    )
    quotation_date: date

    customer: LightingCustomer = Field(
        default_factory=LightingCustomer
    )

    cover_image: Optional[str] = Field(
        default=None,
        max_length=500,
    )
    closing_image: Optional[str] = Field(
        default=None,
        max_length=500,
    )

    products: List[LightingProduct] = Field(
        default_factory=list,
        max_length=200,
    )

    commercial: LightingCommercial = Field(
        default_factory=LightingCommercial
    )

    terms_and_conditions: List[LightingTerm] = Field(
        default_factory=list,
        max_length=100,
    )

    bank_details: LightingBankDetails = Field(
        default_factory=LightingBankDetails
    )

    signature_image: Optional[str] = Field(
        default=None,
        max_length=3_000_000,
    )

    status: Literal[
        "Draft",
        "Pending",
        "Completed",
    ] = "Draft"

    @model_validator(mode="before")
    @classmethod
    def normalize_legacy_terms(cls, value):
        if not isinstance(value, dict):
            return value

        data = dict(value)
        terms = data.get("terms_and_conditions")

        if isinstance(terms, list):
            data["terms_and_conditions"] = [
                {
                    "id": f"legacy_{index + 1}",
                    "text": term,
                    "selected": True,
                    "order": index,
                }
                if isinstance(term, str)
                else term
                for index, term in enumerate(terms)
            ]

        return data

    @model_validator(mode="after")
    def validate_terms(self):
        ids = set()
        orders = set()

        for term in self.terms_and_conditions:
            if term.id in ids:
                raise ValueError(
                    "Duplicate Terms & Conditions ID"
                )

            ids.add(term.id)

            if term.order in orders:
                raise ValueError(
                    "Duplicate Terms & Conditions order"
                )

            orders.add(term.order)

        return self
