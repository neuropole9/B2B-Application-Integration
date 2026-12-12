from datetime import datetime, timezone

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool


def test_normal_application_import_resolves_inquiry_foreign_keys():
    import app.main
    from app.db.base import Base
    from app.modules.quotations.models import Inquiry

    assert "projects" in Base.metadata.tables
    assert "inquiries" in Base.metadata.tables
    assert app.main.app is not None
    assert [foreign_key.column for foreign_key in Inquiry.__table__.foreign_keys]


def test_authorized_inquiry_create_with_project_and_saved_operations(
    monkeypatch,
):
    from app.db.base import Base
    from app.modules.projects.models import Project, ProjectMember
    from app.modules.quotations import routes
    from app.modules.quotations.models import Inquiry
    from app.modules.users.models import User

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(
        engine,
        tables=[
            User.__table__,
            Project.__table__,
            ProjectMember.__table__,
            Inquiry.__table__,
        ],
    )

    user = User(
        id=2,
        clerk_user_id="automation-test-user",
        email="automation-test@example.invalid",
        full_name="Automation Test User",
        role="employee",
        is_active=True,
    )
    with Session(engine, expire_on_commit=False) as db:
        db.add(
            User(
                id=1,
                clerk_user_id="automation-project-manager",
                email="manager@example.invalid",
                full_name="Project Manager",
                role="employee",
                is_active=True,
            )
        )
        db.add(user)
        db.flush()
        db.add(
            Project(
                id=42,
                name="Automation Test Project",
                location="Test location",
                project_manager_id=1,
                created_by=1,
                created_at=datetime.now(timezone.utc),
            )
        )
        db.add(
            ProjectMember(
                project_id=42,
                user_id=2,
                assigned_at=datetime.now(timezone.utc),
            )
        )
        db.commit()

    app = FastAPI()
    app.include_router(routes.router)
    app.dependency_overrides[routes.current_user] = lambda: user
    monkeypatch.setattr(
        routes,
        "Session",
        sessionmaker(bind=engine, expire_on_commit=False),
    )

    payload = {
        "status": "Draft",
        "customer": {
            "name": "Automation Test Customer",
            "project": "Automation Test Project",
        },
        "floors": [],
        "items": [],
        "terms": {
            "discount_amount": 0,
            "tax_percent": 18,
            "gst_enabled": False,
            "shipping": 0,
            "notes": "",
        },
    }

    with TestClient(app) as client:
        products = client.get("/api/products")
        finishes = client.get("/api/finishes")
        assert products.status_code == 200
        assert finishes.status_code == 200
        panel = next(
            product
            for product in products.json()
            if product["category"] == "Switch Panel"
        )
        payload["floors"] = [
            {
                "id": "floor-1",
                "name": "Ground Floor",
                "rooms": [
                    {
                        "id": "room-1",
                        "name": "Office",
                        "boards": [
                            {
                                "id": "board-1",
                                "product_id": panel["id"],
                                "quantity": 2,
                                "unit_price": panel["srp"],
                                "discount_percent": 10,
                                "finish": "",
                            }
                        ],
                    }
                ],
            }
        ]

        preview = client.post("/api/quote/preview", json=payload)
        assert preview.status_code == 200
        assert preview.json()["total"] > 0

        created = client.post(
            "/api/inquiries?project_id=42",
            json=payload,
        )
        assert created.status_code == 201
        inquiry_id = created.json()["id"]
        assert created.json()["project_id"] == 42

        listing = client.get("/api/inquiries")
        assert listing.status_code == 200
        assert [item["id"] for item in listing.json()] == [inquiry_id]

        updated_payload = {
            **payload,
            "status": "Pending",
        }
        updated = client.put(
            f"/api/inquiries/{inquiry_id}",
            json=updated_payload,
        )
        assert updated.status_code == 200
        assert updated.json()["status"] == "Pending"

        loaded = client.get(f"/api/inquiries/{inquiry_id}")
        assert loaded.status_code == 200
        assert loaded.json()["customer"]["name"] == "Automation Test Customer"

        for pdf_kind in ("configuration", "quotation", "combined"):
            pdf_response = client.get(
                f"/api/inquiries/{inquiry_id}/{pdf_kind}.pdf"
            )
            assert pdf_response.status_code == 200
            assert pdf_response.headers["content-type"] == "application/pdf"
            assert pdf_response.content.startswith(b"%PDF")

        deleted = client.delete(f"/api/inquiries/{inquiry_id}")
        assert deleted.status_code == 204

        empty_listing = client.get("/api/inquiries")
        assert empty_listing.status_code == 200
        assert empty_listing.json() == []

    engine.dispose()
