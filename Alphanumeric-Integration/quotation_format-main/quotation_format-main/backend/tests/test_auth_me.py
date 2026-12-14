import io
import json
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.security import require_authenticated_user
from app.core import security
from app.db.base import Base
from app.db.session import get_db
from app.modules.auth.routes import router as auth_router
from app.modules.users.models import User


@pytest.fixture
def auth_app():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine, tables=[User.__table__])
    app = FastAPI()
    app.include_router(auth_router)

    def override_db():
        with Session(engine) as db:
            yield db

    app.dependency_overrides[get_db] = override_db
    yield app, engine
    app.dependency_overrides.clear()
    engine.dispose()


def test_active_registered_clerk_user_is_authorized(auth_app):
    app, engine = auth_app
    with Session(engine) as db:
        db.add(
            User(
                clerk_user_id="registered-clerk-user",
                email="admin@example.test",
                full_name="Quotation Admin",
                role="admin",
                is_active=True,
            )
        )
        db.commit()
    app.dependency_overrides[require_authenticated_user] = (
        lambda: "registered-clerk-user"
    )

    response = TestClient(app).get("/api/auth/me")

    assert response.status_code == 200
    assert response.json()["user"]["role"] == "admin"


@pytest.mark.parametrize(
    ("clerk_user_id", "database_user"),
    [
        ("unregistered-clerk-user", None),
        (
            "disabled-clerk-user",
            User(
                clerk_user_id="disabled-clerk-user",
                email="disabled@example.test",
                full_name="Disabled User",
                role="employee",
                is_active=False,
            ),
        ),
    ],
)
def test_unregistered_or_disabled_clerk_user_is_forbidden(
    auth_app, clerk_user_id, database_user
):
    app, engine = auth_app
    if database_user:
        with Session(engine) as db:
            db.add(database_user)
            db.commit()
    app.dependency_overrides[require_authenticated_user] = lambda: clerk_user_id

    response = TestClient(app).get("/api/auth/me")

    assert response.status_code == 403


def test_missing_clerk_token_is_unauthorized(auth_app):
    app, _ = auth_app

    response = TestClient(app).get("/api/auth/me")

    assert response.status_code == 401


@pytest.mark.parametrize("linked,active,role,status", [
    (True, True, "SUPER_ADMIN", 200),
    (True, False, "SUPER_ADMIN", 403),
    (False, True, "SUPER_ADMIN", 200),
    (False, True, "ADMIN", 200),
    (False, True, "USER", 403),
])
def test_verified_b2b_session_resolves_existing_ownership(auth_app, monkeypatch, linked, active, role, status):
    app, engine = auth_app
    identity = str(uuid4())
    with Session(engine) as db:
        user = User(clerk_user_id="historical-owner", email="owner@example.test",
                    full_name="Historical Owner", role="employee", is_active=active)
        db.add(user)
        db.flush()
        local_id = user.id
        db.commit()

    def introspect(request, timeout):
        assert request.get_header("Authorization") == "Bearer example-token"
        return io.BytesIO(json.dumps({
            "id": identity, "email": "owner@example.test", "name": "B2B Owner", "role": role,
        }).encode())

    monkeypatch.setattr(security, "session_url", "http://b2b.test/session")
    monkeypatch.setattr(security, "identity_links", {identity: local_id} if linked else {})
    monkeypatch.setattr(security.opener, "open", introspect)
    response = TestClient(app).get("/api/auth/me", headers={"Authorization": "Bearer example-token"})
    assert response.status_code == status
    if status == 200 and linked:
        assert response.json()["user"]["id"] == local_id
        assert response.json()["user"]["clerk_user_id"] == "historical-owner"
        assert response.json()["user"]["role"] == "employee"
    if status == 200 and not linked:
        profile = response.json()["user"]
        assert profile["id"] != local_id
        assert profile["clerk_user_id"] == f"b2b:{identity}"
        assert profile["role"] == role.lower()
        again = TestClient(app).get("/api/auth/me", headers={"Authorization": "Bearer example-token"})
        assert again.json()["user"]["id"] == profile["id"]
    with Session(engine) as db:
        assert db.get(User, local_id).clerk_user_id == "historical-owner"
        assert db.get(User, local_id).role == "employee"
        assert len(db.scalars(select(User)).all()) == (2 if status == 200 and not linked else 1)
