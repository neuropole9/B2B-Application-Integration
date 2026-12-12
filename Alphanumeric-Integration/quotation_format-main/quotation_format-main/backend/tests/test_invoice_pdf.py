from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.security import require_authenticated_user
from app.db.session import get_db
from app.modules.invoice import routers as invoice_routes
from app.modules.invoice.signature import DEFAULT_SIGNATURE_PATH


class InvoiceSession:
    def get(self, _model, _invoice_id):
        return SimpleNamespace(
            owner_clerk_id="authorized-user",
            invoice_number="INV-TEST-0001",
        )


def create_invoice_app():
    app = FastAPI()
    app.include_router(invoice_routes.router, prefix="/api/invoice")
    app.dependency_overrides[get_db] = InvoiceSession
    return app


def test_invoice_pdf_endpoint_returns_pdf_headers(monkeypatch):
    app = create_invoice_app()
    app.dependency_overrides[require_authenticated_user] = (
        lambda: "authorized-user"
    )
    app.dependency_overrides[invoice_routes.require_invoice_access] = (
        lambda: None
    )
    monkeypatch.setattr(
        invoice_routes,
        "build_invoice_pdf",
        lambda _invoice: b"%PDF-1.4\ninvoice\n%%EOF",
    )

    response = TestClient(app).get("/api/invoice/invoices/1/pdf")

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.headers["content-disposition"] == (
        'attachment; filename="INV-TEST-0001.pdf"'
    )
    assert response.content.startswith(b"%PDF-1.4")


def test_invoice_pdf_endpoint_keeps_authentication_required():
    app = create_invoice_app()

    response = TestClient(app).get("/api/invoice/invoices/1/pdf")

    assert response.status_code == 401


def test_default_invoice_signature_endpoint_serves_general_quotation_asset():
    app = create_invoice_app()
    app.dependency_overrides[require_authenticated_user] = (
        lambda: "authorized-user"
    )
    app.dependency_overrides[invoice_routes.require_invoice_access] = (
        lambda: None
    )

    response = TestClient(app).get("/api/invoice/signature/default")

    assert response.status_code == 200
    assert response.headers["content-type"] == "image/png"
    assert response.content == DEFAULT_SIGNATURE_PATH.read_bytes()
