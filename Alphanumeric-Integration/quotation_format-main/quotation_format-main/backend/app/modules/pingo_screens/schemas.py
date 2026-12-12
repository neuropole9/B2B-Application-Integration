from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class WorkspaceUpdate(BaseModel):
    model_config = ConfigDict(extra="ignore")

    company: dict[str, Any]
    customers: list[dict[str, Any]] = Field(max_length=1000)
    quotations: list[dict[str, Any]] = Field(max_length=1000)
    ui: dict[str, Any] = Field(default_factory=dict)


class IssueRequest(BaseModel):
    quotation: dict[str, Any]
    company: dict[str, Any]
    totals: dict[str, Any]
    pdf_base64: str = Field(min_length=12, max_length=35_000_000)


class IssueResponse(BaseModel):
    quotation: dict[str, Any]
    storage_path: str
