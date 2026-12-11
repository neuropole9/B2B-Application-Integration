from fastapi.testclient import TestClient

from app.db import Base, SessionLocal, engine
from app.main import app
from tests.seed_fixture import seed


Base.metadata.create_all(bind=engine)
with SessionLocal() as database:
    seed(database)


def csrf(client: TestClient) -> dict[str, str | None]:
    return {"X-CSRF-Token": client.cookies.get("csrf_token")}


def test_admin_can_update_own_profile():
    with TestClient(app) as client:
        login = client.post(
            "/api/v1/auth/login",
            json={"email": "fixture-admin@example.com", "password": "Admin@12345"},
        )
        assert login.status_code == 200

        updated = client.patch(
            "/api/v1/auth/profile",
            headers=csrf(client),
            json={"name": "Updated Internal Owner", "phone": "+91 90000 00000"},
        )
        assert updated.status_code == 200, updated.text
        assert updated.json()["user"]["name"] == "Updated Internal Owner"
        assert updated.json()["user"]["phone"] == "+91 90000 00000"

        current = client.get("/api/v1/auth/me")
        assert current.status_code == 200
        assert current.json()["user"]["name"] == "Updated Internal Owner"
        assert current.json()["user"]["phone"] == "+91 90000 00000"


def test_profile_name_cannot_be_blank():
    with TestClient(app) as client:
        assert client.post(
            "/api/v1/auth/login",
            json={"email": "fixture-admin@example.com", "password": "Admin@12345"},
        ).status_code == 200
        response = client.patch(
            "/api/v1/auth/profile",
            headers=csrf(client),
            json={"name": "   ", "phone": None},
        )
        assert response.status_code == 422
