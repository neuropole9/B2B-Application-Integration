from datetime import date, datetime
from typing import Optional, List
from pydantic import BaseModel, Field, ConfigDict, field_validator, model_validator


DEFAULT_DECLARATION_TEXTS = (
    "Goods once sold will not be taken back or exchanged.",
    "Risk and responsibility cease once goods are dispatched.",
    "Delay in payment will be charged at 24% after 7 days.",
)


def default_declarations():
    return [
        {"id": f"default-{index + 1}", "text": text, "selected": True}
        for index, text in enumerate(DEFAULT_DECLARATION_TEXTS)
    ]


DEFAULT_DECLARATIONS_BY_ID = {
    f"default-{index + 1}": text
    for index, text in enumerate(DEFAULT_DECLARATION_TEXTS)
}


class DeclarationInput(BaseModel):
    id: str = Field(min_length=1)
    text: str = Field(min_length=1)
    selected: bool = True

    @field_validator("text")
    @classmethod
    def require_nonempty_text(cls, value):
        value = value.strip()
        if not value:
            raise ValueError("Declaration text cannot be empty")
        return value

    @model_validator(mode="after")
    def keep_default_text_static(self):
        expected = DEFAULT_DECLARATIONS_BY_ID.get(self.id)
        if expected is not None and self.text != expected:
            raise ValueError("Default declaration text cannot be changed")
        return self


class CompanyDefaults(BaseModel):
    name: str
    address: str
    gstin: Optional[str] = None
    state: str
    state_code: str
    phone: str
    email: str
    account_holder: Optional[str] = None
    bank_name: Optional[str] = None
    account_number: Optional[str] = None
    branch: Optional[str] = None
    ifsc: Optional[str] = None

class ProductCreate(BaseModel):
    name: str = Field(min_length=1)
    description: str = ""
    sku: Optional[str] = None
    hsn_sac: str = ""
    unit: str = "Nos"
    price: float = Field(ge=0)
    gst_rate: float = Field(ge=0, le=100)
    stock_quantity: float = Field(default=0, ge=0)

class ProductOut(ProductCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int

class InvoiceItemInput(BaseModel):
    product_id: Optional[int] = None
    description: str = Field(min_length=1)
    hsn_sac: str = ""
    unit: str = "Nos"
    quantity: float = Field(gt=0)
    unit_price: float = Field(ge=0)
    discount: float = Field(default=0, ge=0, le=100)
    gst_rate: float = Field(default=18, ge=0, le=100)

class InvoiceItemOut(InvoiceItemInput):
    model_config = ConfigDict(from_attributes=True)
    id: int
    line_total: float
    taxable: float
    cgst: float
    sgst: float
    igst: float

class InvoiceCreate(BaseModel):
    customer_id: Optional[int] = None
    customer_name: str = Field(min_length=1)
    customer_address: str = Field(min_length=1)
    customer_phone: str = ""
    customer_email: str = ""
    customer_gstin: Optional[str] = None
    customer_state: str = ""
    customer_state_code: str = ""
    company_name: Optional[str] = None
    company_address: Optional[str] = None
    company_gstin: Optional[str] = None
    company_state: Optional[str] = None
    company_state_code: Optional[str] = None
    company_phone: Optional[str] = None
    company_email: Optional[str] = None
    consignee_name: Optional[str] = None
    consignee_address: Optional[str] = None
    consignee_gstin: Optional[str] = None
    consignee_state: Optional[str] = None
    consignee_state_code: Optional[str] = None
    consignee_phone: Optional[str] = None
    consignee_email: Optional[str] = None
    same_as_billing: bool = True
    bank_account_holder: Optional[str] = None
    bank_name: Optional[str] = None
    bank_account_number: Optional[str] = None
    bank_branch: Optional[str] = None
    bank_ifsc: Optional[str] = None
    declarations: List[DeclarationInput] = Field(default_factory=default_declarations)
    signature_image: Optional[str] = Field(default=None, max_length=3_000_000)
    invoice_date: date
    due_date: date
    place_of_supply: str
    place_state_code: str
    payment_terms: str = ""
    delivery_note: Optional[str] = None
    reference_no: Optional[str] = None
    reference_date: Optional[date] = None
    other_references: Optional[str] = None
    buyers_order_no: Optional[str] = None
    buyers_order_date: Optional[date] = None
    dispatch_document_no: Optional[str] = None
    delivery_note_date: Optional[date] = None
    dispatched_through: Optional[str] = None
    destination: Optional[str] = None
    terms_of_delivery: Optional[str] = None
    payment_status: str = "unpaid"
    status: str = "draft"
    notes: Optional[str] = None
    items: List[InvoiceItemInput] = Field(min_length=1)

    @model_validator(mode="after")
    def keep_default_declarations(self):
        by_id = {item.id: item for item in self.declarations}
        fixed = [
            by_id.get(
                f"default-{index + 1}",
                DeclarationInput(id=f"default-{index + 1}", text=text, selected=True),
            )
            for index, text in enumerate(DEFAULT_DECLARATION_TEXTS)
        ]
        custom = [
            item
            for item in self.declarations
            if item.id not in DEFAULT_DECLARATIONS_BY_ID
        ]
        self.declarations = [*fixed, *custom]
        return self

class InvoiceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    invoice_number: str
    company_id: int
    customer_id: Optional[int]
    owner_clerk_id: Optional[str]
    customer_name: str
    customer_address: str
    customer_phone: str
    customer_email: str
    customer_gstin: Optional[str]
    customer_state: str
    customer_state_code: str
    company_name: Optional[str]
    company_address: Optional[str]
    company_gstin: Optional[str]
    company_state: Optional[str]
    company_state_code: Optional[str]
    company_phone: Optional[str]
    company_email: Optional[str]
    consignee_name: Optional[str]
    consignee_address: Optional[str]
    consignee_gstin: Optional[str]
    consignee_state: Optional[str]
    consignee_state_code: Optional[str]
    consignee_phone: Optional[str]
    consignee_email: Optional[str]
    same_as_billing: bool
    bank_account_holder: Optional[str]
    bank_name: Optional[str]
    bank_account_number: Optional[str]
    bank_branch: Optional[str]
    bank_ifsc: Optional[str]
    declarations: Optional[List[DeclarationInput]]
    signature_path: Optional[str]
    invoice_date: date
    due_date: date
    place_of_supply: str
    place_state_code: str
    payment_terms: str
    delivery_note: Optional[str]
    reference_no: Optional[str]
    reference_date: Optional[date]
    other_references: Optional[str]
    buyers_order_no: Optional[str]
    buyers_order_date: Optional[date]
    dispatch_document_no: Optional[str]
    delivery_note_date: Optional[date]
    dispatched_through: Optional[str]
    destination: Optional[str]
    terms_of_delivery: Optional[str]
    payment_status: str
    status: str
    notes: Optional[str]
    subtotal: float
    cgst: float
    sgst: float
    igst: float
    total_gst: float
    round_off: float
    grand_total: float
    created_at: datetime
    updated_at: datetime
    items: List[InvoiceItemOut]
