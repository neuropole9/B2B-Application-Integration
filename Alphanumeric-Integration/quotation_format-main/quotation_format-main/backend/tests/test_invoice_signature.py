import base64
from io import BytesIO
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from PIL import Image
from reportlab.lib.units import mm
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.security import require_authenticated_user
from app.db.base import Base
from app.db.session import get_db
from app.modules.invoice import routers as invoice_routes
from app.modules.invoice.models import (
    Company,
    Customer,
    Invoice,
    InvoiceItem,
    Product,
)
from app.modules.invoice.pdf import _signature_flowable, build_invoice_pdf
from app.modules.invoice.signature import (
    DEFAULT_SIGNATURE_PATH,
    decode_signature_data_url,
    save_signature_image,
    signature_storage_path,
)
from app.modules.users.models import User


def _png_data_url():
    image = Image.new("RGB", (4, 2), "black")
    output = BytesIO()
    image.save(output, format="PNG")
    encoded = base64.b64encode(output.getvalue()).decode("ascii")
    return f"data:image/png;base64,{encoded}"


def test_default_signature_uses_original_general_quotation_asset():
    assert signature_storage_path("default") == DEFAULT_SIGNATURE_PATH
    signature = _signature_flowable(
        SimpleNamespace(signature_path="default"),
        None,
    )

    assert signature is not None
    assert signature.drawHeight <= 13 * mm
    with Image.open(DEFAULT_SIGNATURE_PATH) as image:
        expected_ratio = image.width / image.height
    assert signature.drawWidth / signature.drawHeight == pytest.approx(
        expected_ratio
    )


def test_custom_signature_is_validated_persisted_and_loaded(
    monkeypatch,
    tmp_path,
):
    monkeypatch.setenv("MEDIA_ROOT", str(tmp_path))
    data_url = _png_data_url()
    image_bytes, extension = decode_signature_data_url(data_url)
    signature_path = save_signature_image(image_bytes, extension)
    stored_path = signature_storage_path(signature_path)

    assert stored_path is not None
    assert stored_path.read_bytes() == image_bytes
    signature = _signature_flowable(
        SimpleNamespace(signature_path=signature_path),
        None,
    )
    assert signature is not None


def test_unsigned_invoice_does_not_get_a_signature():
    assert _signature_flowable(
        SimpleNamespace(signature_path=None),
        None,
    ) is None


def test_pdf_preview_uses_uploaded_signature_image():
    signature = _signature_flowable(
        SimpleNamespace(signature_path=None),
        _png_data_url(),
    )

    assert signature is not None
    assert signature.drawWidth / signature.drawHeight == pytest.approx(2)


def test_signature_validation_rejects_invalid_images():
    with pytest.raises(ValueError, match="Invalid signature image"):
        decode_signature_data_url("data:image/png;base64,YmFk")


def test_invoice_default_custom_restore_edit_and_pdf_operations(
    monkeypatch,
    tmp_path,
):
    monkeypatch.setenv("MEDIA_ROOT", str(tmp_path))
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(
        engine,
        tables=[
            Company.__table__,
            Customer.__table__,
            Product.__table__,
            Invoice.__table__,
            InvoiceItem.__table__,
            User.__table__,
        ],
    )
    session_factory = sessionmaker(bind=engine, expire_on_commit=False)
    with session_factory() as session:
        session.add(
            Company(
                name="ALPHANUMERIC INNOVATIONS PRIVATE LIMITED",
                address="Company address",
                phone="9000000000",
                email="billing@example.test",
                state="Telangana",
                state_code="36",
            )
        )
        session.commit()

    app = FastAPI()
    app.include_router(invoice_routes.router, prefix="/api/invoice")

    def override_db():
        with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[require_authenticated_user] = (
        lambda: "authorized-user"
    )
    app.dependency_overrides[invoice_routes.require_invoice_access] = (
        lambda: None
    )

    pdf_calls = []

    def fake_build_invoice_pdf(invoice, signature_image=None):
        pdf_calls.append(
            (getattr(invoice, "signature_path", None), signature_image)
        )
        return b"%PDF-1.4\ninvoice\n%%EOF"

    monkeypatch.setattr(
        invoice_routes,
        "build_invoice_pdf",
        fake_build_invoice_pdf,
    )

    payload = {
        "customer_name": "Buyer",
        "customer_address": "Buyer address",
        "invoice_date": "2026-12-01",
        "due_date": "2026-12-08",
        "place_of_supply": "Telangana",
        "place_state_code": "36",
        "declarations": [
            {
                "id": "default-1",
                "text": "Goods once sold will not be taken back or exchanged.",
                "selected": True,
            },
            {
                "id": "default-2",
                "text": "Risk and responsibility cease once goods are dispatched.",
                "selected": True,
            },
            {
                "id": "default-3",
                "text": "Delay in payment will be charged at 24% after 7 days.",
                "selected": True,
            },
        ],
        "items": [
            {
                "description": "Test item",
                "quantity": 1,
                "unit_price": 100,
            }
        ],
    }

    with TestClient(app) as client:
        created = client.post("/api/invoice/invoices", json=payload)
        assert created.status_code == 201
        invoice_id = created.json()["id"]
        assert created.json()["signature_path"] == "default"
        with session_factory() as session:
            new_invoice = session.get(Invoice, invoice_id)
            default_pdf = build_invoice_pdf(new_invoice)
        assert default_pdf.startswith(b"%PDF-")
        assert b"/Subtype /Image" in default_pdf
        with monkeypatch.context() as actual_pdf_builder:
            actual_pdf_builder.setattr(
                invoice_routes,
                "build_invoice_pdf",
                build_invoice_pdf,
            )
            downloaded_default_pdf = client.get(
                f"/api/invoice/invoices/{invoice_id}/pdf"
            )
        assert downloaded_default_pdf.status_code == 200
        assert downloaded_default_pdf.headers["content-type"] == "application/pdf"
        assert downloaded_default_pdf.content.startswith(b"%PDF-")
        assert b"/Subtype /Image" in downloaded_default_pdf.content

        invalid_upload = client.put(
            f"/api/invoice/invoices/{invoice_id}",
            json={**payload, "signature_image": "data:image/png;base64,YmFk"},
        )
        assert invalid_upload.status_code == 422
        assert client.get(
            f"/api/invoice/invoices/{invoice_id}"
        ).json()["signature_path"] == "default"

        preview_default = client.post(
            "/api/invoice/invoices/pdf-preview",
            json={**payload, "signature_image": "default"},
        )
        assert preview_default.status_code == 200
        assert pdf_calls[-1] == (None, "default")

        custom_data_url = _png_data_url()
        custom_payload = {**payload, "signature_image": custom_data_url}
        edited = client.put(
            f"/api/invoice/invoices/{invoice_id}",
            json=custom_payload,
        )
        assert edited.status_code == 200
        custom_path = edited.json()["signature_path"]
        assert custom_path.startswith("custom:")

        reopened = client.get(f"/api/invoice/invoices/{invoice_id}")
        assert reopened.status_code == 200
        assert reopened.json()["signature_path"] == custom_path
        signature_response = client.get(
            f"/api/invoice/invoices/{invoice_id}/signature"
        )
        assert signature_response.status_code == 200
        assert signature_response.content == decode_signature_data_url(
            custom_data_url
        )[0]
        with session_factory() as session:
            saved_invoice = session.get(Invoice, invoice_id)
            actual_pdf = build_invoice_pdf(saved_invoice)
        assert actual_pdf.startswith(b"%PDF-")
        assert b"/Subtype /Image" in actual_pdf

        viewed_pdf = client.get(f"/api/invoice/invoices/{invoice_id}/pdf")
        downloaded_pdf = client.get(
            f"/api/invoice/invoices/{invoice_id}/pdf"
        )
        assert viewed_pdf.status_code == 200
        assert downloaded_pdf.status_code == 200
        assert pdf_calls[-1] == (custom_path, None)

        preview = client.post(
            "/api/invoice/invoices/pdf-preview",
            json=custom_payload,
        )
        assert preview.status_code == 200
        assert pdf_calls[-1] == (None, custom_data_url)

        restored = client.put(
            f"/api/invoice/invoices/{invoice_id}",
            json={**payload, "signature_image": "default"},
        )
        assert restored.status_code == 200
        assert restored.json()["signature_path"] == "default"
        assert client.get(
            f"/api/invoice/invoices/{invoice_id}/signature"
        ).status_code == 404
        assert client.get(
            f"/api/invoice/invoices/{invoice_id}/pdf"
        ).status_code == 200
        assert pdf_calls[-1] == ("default", None)

        another_invoice = client.post(
            "/api/invoice/invoices",
            json={**payload, "signature_image": custom_data_url},
        )
        assert another_invoice.status_code == 201
        assert another_invoice.json()["signature_path"].startswith("custom:")
        assert another_invoice.json()["signature_path"] != custom_path
        assert client.get(
            f"/api/invoice/invoices/{invoice_id}"
        ).json()["signature_path"] == "default"

    with TestClient(app) as restarted_client:
        persisted_signature = restarted_client.get(
            f"/api/invoice/invoices/{another_invoice.json()['id']}/signature"
        )
        assert persisted_signature.status_code == 200
        assert persisted_signature.content == decode_signature_data_url(
            custom_data_url
        )[0]
    engine.dispose()
