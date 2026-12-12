from io import BytesIO
from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient
from PIL import Image

from app.modules.general_quotation.pdf_service import DEFAULT_SIGNATURE_PATH
from app.modules.pingo_screens import router as pingo_routes


def _png_bytes() -> bytes:
    image = Image.new("RGB", (4, 2), "black")
    output = BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()


def _client_for_user(user):
    app = FastAPI()
    app.include_router(pingo_routes.router)
    app.dependency_overrides[pingo_routes.get_pingo_user] = lambda: user
    return TestClient(app)


def test_default_signature_endpoint_serves_original_asset_privately():
    client = _client_for_user(SimpleNamespace(clerk_user_id="pingo-user"))

    response = client.get("/api/pingo-screens/signature/default")

    assert response.status_code == 200
    assert response.headers["content-type"] == "image/png"
    assert response.headers["cache-control"] == "private, no-store"
    assert response.content == DEFAULT_SIGNATURE_PATH.read_bytes()


def test_default_signature_endpoint_requires_pingo_authentication():
    app = FastAPI()
    app.include_router(pingo_routes.router)

    response = TestClient(app).get("/api/pingo-screens/signature/default")

    assert response.status_code in {401, 403}


def test_uploaded_signature_is_validated_persisted_and_user_scoped(monkeypatch, tmp_path):
    monkeypatch.setenv("MEDIA_ROOT", str(tmp_path))
    owner = SimpleNamespace(clerk_user_id="pingo-owner")
    client = _client_for_user(owner)
    image_bytes = _png_bytes()

    response = client.post(
        "/api/pingo-screens/signature",
        files={"file": ("signature.png", image_bytes, "image/png")},
    )

    assert response.status_code == 200
    signature_id = response.json()["signature_id"]
    stored_response = client.get(f"/api/pingo-screens/signature/{signature_id}")
    assert stored_response.status_code == 200
    assert stored_response.content == image_bytes

    owner.clerk_user_id = "different-user"
    assert client.get(f"/api/pingo-screens/signature/{signature_id}").status_code == 404


def test_upload_rejects_corrupted_or_unsupported_images():
    client = _client_for_user(SimpleNamespace(clerk_user_id="pingo-user"))

    corrupted = client.post(
        "/api/pingo-screens/signature",
        files={"file": ("signature.png", b"not an image", "image/png")},
    )
    unsupported = client.post(
        "/api/pingo-screens/signature",
        files={"file": ("signature.webp", b"not an image", "image/webp")},
    )

    assert corrupted.status_code == 422
    assert unsupported.status_code == 422


def test_upload_rejects_oversized_files_and_images():
    client = _client_for_user(SimpleNamespace(clerk_user_id="pingo-user"))
    oversized = client.post(
        "/api/pingo-screens/signature",
        files={"file": ("large.png", b"x" * (2 * 1024 * 1024 + 1), "image/png")},
    )
    large_image = Image.new("1", (5001, 5000), 0)
    output = BytesIO()
    large_image.save(output, format="PNG")
    large_dimensions = client.post(
        "/api/pingo-screens/signature",
        files={"file": ("large-dimensions.png", output.getvalue(), "image/png")},
    )

    assert oversized.status_code == 422
    assert large_dimensions.status_code == 422
