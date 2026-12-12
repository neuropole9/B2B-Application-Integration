import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.security import require_authenticated_user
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
