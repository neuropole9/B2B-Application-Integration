from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, condecimal, field_validator


OrderStatus = Literal["DRAFT", "ISSUED", "COMPLETED"]
Money = condecimal(max_digits=18, decimal_places=2, ge=0)
Quantity = condecimal(max_digits=16, decimal_places=3, ge=0)


class CompanySnapshot(BaseModel):
    model_config = ConfigDict(extra="forbid")

    legalName: str = Field(max_length=255)
    displayName: str = Field(max_length=255)
    address: str = Field(max_length=4000)
    gstin: str = Field(default="", max_length=32)
    cin: str = Field(default="", max_length=32)
    footerName: str = Field(max_length=255)
    footerAddress: str = Field(max_length=2000)
    logoAssetId: int | None = None
    useDefaultLogo: bool = True
    sealAssetId: int | None = None
    signatureAssetId: int | None = None
    includeSeal: bool = False
    includeSignature: bool = False


class SupplierSnapshot(BaseModel):
    model_config = ConfigDict(extra="forbid")

    companyName: str = Field(default="", max_length=255)
    contactPerson: str = Field(default="", max_length=255)
    gstin: str = Field(default="", max_length=32)
    includeGstin: bool = True
    address: str = Field(default="", max_length=4000)
    city: str = Field(default="", max_length=120)
    state: str = Field(default="", max_length=120)
    postalCode: str = Field(default="", max_length=24)
    country: str = Field(default="India", max_length=120)
    email: str = Field(default="", max_length=320)
    phone: str = Field(default="", max_length=40)
    notes: str = Field(default="", max_length=4000)


class MaterialItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1, max_length=64)
    description: str = Field(default="", max_length=10000)
    unit: str = Field(default="Nos", max_length=40)
    quantity: Quantity = Decimal("0")
    unitRate: Money = Decimal("0.00")
    manualAmountOverride: Money | None = None


class TermItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1, max_length=80)
    title: str = Field(max_length=500)
    description: str = Field(max_length=30000)
    selected: bool = True


class PurchaseOrderDocument(BaseModel):
    model_config = ConfigDict(extra="forbid")

    purchaseOrderNumber: str = Field(max_length=120)
    purchaseOrderDate: date
    salutation: str = Field(default="Dear Sir,", max_length=255)
    subject: str = Field(default="", max_length=500)
    reference: str = Field(default="", max_length=1000)
    introduction: str = Field(default="", max_length=10000)
    company: CompanySnapshot
    supplier: SupplierSnapshot
    supplierId: int | None = None
    closingParagraphs: list[str] = Field(default_factory=list, max_length=3)
    materials: list[MaterialItem] = Field(default_factory=list, max_length=500)
    terms: list[TermItem] = Field(default_factory=list, max_length=100)
    projectTermsReviewed: bool = False

    @field_validator("closingParagraphs")
    @classmethod
    def at_most_three_closings(cls, value: list[str]) -> list[str]:
        if len(value) != 3:
            raise ValueError("Exactly three closing paragraphs are required.")
        return value


class PurchaseOrderSaveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: OrderStatus = "DRAFT"
    document: PurchaseOrderDocument


class PurchaseOrderSummary(BaseModel):
    id: int
    purchaseOrderNumber: str
    purchaseOrderDate: date
    supplierName: str
    subject: str
    totalAmount: Decimal
    status: OrderStatus
    createdBy: str
    createdAt: datetime
    updatedAt: datetime


class PurchaseOrderResponse(PurchaseOrderSummary):
    document: PurchaseOrderDocument


class PurchaseOrderListResponse(BaseModel):
    items: list[PurchaseOrderSummary]
    total: int
    page: int
    pageSize: int


class DashboardResponse(BaseModel):
    total: int
    drafts: int
    completed: int
    purchaseValue: Decimal
    recent: list[PurchaseOrderSummary]


class SupplierInput(SupplierSnapshot):
    pass


class SupplierResponse(SupplierSnapshot):
    id: int
    isActive: bool
    createdBy: str
    createdAt: datetime
    updatedAt: datetime


class SupplierListResponse(BaseModel):
    items: list[SupplierResponse]


class CompanySettings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    company: CompanySnapshot
    defaultSalutation: str = Field(max_length=255)
    defaultIntroduction: str = Field(max_length=10000)
    closingParagraphs: list[str] = Field(min_length=3, max_length=3)
    terms: list[TermItem] = Field(default_factory=list, max_length=100)


class AssetResponse(BaseModel):
    id: int
    purpose: str
    contentType: str
    dataUrl: str
