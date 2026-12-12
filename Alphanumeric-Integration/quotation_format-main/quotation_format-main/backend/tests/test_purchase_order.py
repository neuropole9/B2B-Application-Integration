from copy import deepcopy
from datetime import date
from decimal import Decimal
from io import BytesIO
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from io import StringIO

import pdfplumber
import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import UniqueConstraint, create_engine
from sqlalchemy.dialects import mysql, postgresql
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool
from alembic.migration import MigrationContext
from alembic.operations import Operations

from app.db.base import Base
from app.db.session import get_db
from app.modules.purchase_order.defaults import DEFAULT_SETTINGS, DEFAULT_TERMS
from app.modules.purchase_order.models import (
    PurchaseOrder,
    PurchaseOrderAsset,
    PurchaseOrderCompanySettings,
    PurchaseOrderItem,
    PurchaseOrderSupplier,
)
from app.modules.purchase_order.pdf_service import build_purchase_order_pdf, safe_filename
from app.modules.purchase_order.router import active_user, router as purchase_order_router
from app.modules.purchase_order.schemas import PurchaseOrderDocument
from app.modules.purchase_order.service import (
    calculate_total,
    create_order,
    duplicate_order,
    get_order,
)
from app.modules.users.models import User


def sample_document() -> PurchaseOrderDocument:
    settings = deepcopy(DEFAULT_SETTINGS)
    return PurchaseOrderDocument(
        purchaseOrderNumber="ANI/TEST/26-27/001",
        purchaseOrderDate=date(2026, 11, 27),
        salutation="Dear Sir,",
        subject="Sample equipment order",
        reference="Test reference",
        introduction="This is isolated test data.",
        company=settings["company"],
        supplier={
            "companyName": "Test Supplier Ltd",
            "address": "1 Test Road\nHyderabad",
            "gstin": "TESTGSTIN",
        },
        closingParagraphs=settings["closingParagraphs"],
        materials=[
            {
                "id": "material-1",
                "description": "11KV HT outdoor panel\nABB make",
                "unit": "Nos",
                "quantity": "1.5",
                "unitRate": "1450000.00",
            },
            {
                "id": "material-2",
                "description": "Cable set",
                "unit": "Set",
                "quantity": "2",
                "unitRate": "100.00",
                "manualAmountOverride": "50.00",
            },
        ],
        terms=deepcopy(DEFAULT_TERMS),
    )


@pytest.fixture
def isolated_session():
    engine = create_engine("sqlite://")
    tables = [
        PurchaseOrderSupplier.__table__,
        PurchaseOrder.__table__,
        PurchaseOrderItem.__table__,
    ]
    Base.metadata.create_all(engine, tables=tables)
    with Session(engine) as db:
        yield db
    engine.dispose()


@pytest.fixture
def isolated_api():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    tables = [
        PurchaseOrder.__table__,
        PurchaseOrderItem.__table__,
        PurchaseOrderSupplier.__table__,
        PurchaseOrderCompanySettings.__table__,
        PurchaseOrderAsset.__table__,
    ]
    Base.metadata.create_all(engine, tables=tables)
    user = User(
        id=1,
        clerk_user_id="isolated-admin",
        email="admin@example.invalid",
        full_name="Isolated Admin",
        role="admin",
        is_active=True,
    )
    app = FastAPI()
    app.include_router(purchase_order_router)

    def override_db():
        with Session(engine) as db:
            yield db

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[active_user] = lambda: user
    with TestClient(app) as client:
        yield client
    engine.dispose()


def test_settings_seed_is_idempotent_and_empty_dashboard_returns_real_zeroes(isolated_api):
    settings_response = isolated_api.get("/api/purchase-orders/settings")
    assert settings_response.status_code == 200
    defaults = settings_response.json()
    assert len(defaults["terms"]) == 20
    assert defaults["company"]["legalName"] == DEFAULT_SETTINGS["company"]["legalName"]
    assert defaults["defaultIntroduction"] == (
        "We are pleased to issue a work order for supply of 11KV HT VCB Panel Boards"
    )

    customized = deepcopy(defaults)
    customized["company"]["displayName"] = "Customized Test Company"
    saved = isolated_api.put("/api/purchase-orders/settings", json=customized)
    assert saved.status_code == 200
    assert saved.json()["company"]["displayName"] == "Customized Test Company"

    reloaded = isolated_api.get("/api/purchase-orders/settings")
    assert reloaded.status_code == 200
    assert reloaded.json()["company"]["displayName"] == "Customized Test Company"

    dashboard = isolated_api.get("/api/purchase-orders/dashboard")
    assert dashboard.status_code == 200
    assert dashboard.json()["total"] == 0
    assert dashboard.json()["drafts"] == 0
    assert dashboard.json()["completed"] == 0
    assert Decimal(str(dashboard.json()["purchaseValue"])) == Decimal("0.00")
    assert dashboard.json()["recent"] == []

    suppliers = isolated_api.get("/api/purchase-orders/suppliers")
    assert suppliers.status_code == 200
    assert suppliers.json()["items"] == []
    orders = isolated_api.get("/api/purchase-orders")
    assert orders.status_code == 200
    assert orders.json()["items"] == []
    assert orders.json()["total"] == 0


def test_isolated_api_supports_supplier_orders_draft_update_and_pdf(isolated_api):
    supplier_payload = {
        "companyName": "Isolated Test Supplier",
        "contactPerson": "Test Contact",
        "gstin": "",
        "address": "1 Test Road",
        "city": "Hyderabad",
        "state": "Telangana",
        "postalCode": "500001",
        "country": "India",
        "email": "supplier@example.invalid",
        "phone": "0000000000",
        "notes": "Isolated test data only",
    }
    created_supplier = isolated_api.post(
        "/api/purchase-orders/suppliers", json=supplier_payload
    )
    assert created_supplier.status_code == 201
    supplier_id = created_supplier.json()["id"]
    supplier_list = isolated_api.get("/api/purchase-orders/suppliers")
    assert supplier_list.status_code == 200
    assert supplier_list.json()["items"][0]["id"] == supplier_id

    updated_supplier_payload = {**supplier_payload, "contactPerson": "Updated Contact"}
    updated_supplier = isolated_api.patch(
        f"/api/purchase-orders/suppliers/{supplier_id}",
        json=updated_supplier_payload,
    )
    assert updated_supplier.status_code == 200
    assert updated_supplier.json()["contactPerson"] == "Updated Contact"

    draft = sample_document().model_dump(mode="json")
    draft["purchaseOrderNumber"] = ""
    draft["supplierId"] = supplier_id
    draft["supplier"]["companyName"] = "Isolated Test Supplier"
    saved_draft = isolated_api.post(
        "/api/purchase-orders",
        json={"document": draft, "status": "DRAFT"},
    )
    assert saved_draft.status_code == 201
    draft_result = saved_draft.json()
    assert draft_result["status"] == "DRAFT"
    assert draft_result["purchaseOrderNumber"].startswith("DRAFT-")

    autosaved_document = draft_result["document"]
    autosaved_document["subject"] = "Autosaved test update"
    autosaved = isolated_api.patch(
        f"/api/purchase-orders/{draft_result['id']}",
        json={"document": autosaved_document, "status": "DRAFT"},
    )
    assert autosaved.status_code == 200
    assert autosaved.json()["document"]["subject"] == "Autosaved test update"

    issued_document = sample_document().model_dump(mode="json")
    issued_document["purchaseOrderNumber"] = "ANI/ISOLATED/ISSUED-001"
    issued_document["supplierId"] = supplier_id
    issued_document["supplier"]["companyName"] = "Isolated Test Supplier"
    issued_document["projectTermsReviewed"] = True
    issued = isolated_api.post(
        "/api/purchase-orders",
        json={"document": issued_document, "status": "ISSUED"},
    )
    assert issued.status_code == 201
    assert issued.json()["status"] == "ISSUED"

    listed = isolated_api.get("/api/purchase-orders")
    assert listed.status_code == 200
    assert listed.json()["total"] == 2
    assert len(listed.json()["items"]) == 2

    preview = isolated_api.post(
        "/api/purchase-orders/preview", json=issued_document
    )
    assert preview.status_code == 200
    assert preview.headers["content-type"] == "application/pdf"
    download = isolated_api.get(f"/api/purchase-orders/{issued.json()['id']}/pdf")
    assert download.status_code == 200
    assert download.headers["content-type"] == "application/pdf"

    dashboard = isolated_api.get("/api/purchase-orders/dashboard")
    assert dashboard.status_code == 200
    assert dashboard.json()["total"] == 2
    assert dashboard.json()["drafts"] == 1
    assert Decimal(str(dashboard.json()["purchaseValue"])) == Decimal("2175050.00")


def test_decimal_totals_and_backend_persistence_are_authoritative(isolated_session):
    user = User(
        id=1,
        clerk_user_id="test-user",
        email="test@example.invalid",
        full_name="Test User",
        role="employee",
        is_active=True,
    )
    document = sample_document()

    assert calculate_total(document) == Decimal("2175050.00")

    saved = create_order(isolated_session, document, "DRAFT", user)
    assert saved.total_amount == Decimal("2175050.00")
    assert len(saved.items) == 2
    assert saved.items[1].calculated_amount == Decimal("200.00")
    assert saved.items[1].effective_amount == Decimal("50.00")
    assert get_order(isolated_session, saved.id, user).purchase_order_number == "ANI/TEST/26-27/001"

    other_user = User(
        id=2,
        clerk_user_id="other-user",
        email="other@example.invalid",
        full_name="Other User",
        role="employee",
        is_active=True,
    )
    with pytest.raises(HTTPException) as error:
        get_order(isolated_session, saved.id, other_user)
    assert error.value.status_code == 404

    duplicate = duplicate_order(isolated_session, saved.id, user)
    assert duplicate.id != saved.id
    assert duplicate.purchase_order_number != saved.purchase_order_number
    assert duplicate.status == "DRAFT"
    assert duplicate.document_snapshot["projectTermsReviewed"] is False


def test_pdf_has_six_material_columns_all_default_terms_and_safe_filename():
    document = sample_document()
    pdf, filename = build_purchase_order_pdf(document, lambda _asset_id: None)
    assert filename == "Purchase_Order_ANI_TEST_26-27_001.pdf"
    assert safe_filename("Purchase_Order_ANI/TEST/001.pdf") == "Purchase_Order_ANI_TEST_001.pdf"

    with pdfplumber.open(BytesIO(pdf)) as generated:
        assert len(generated.pages) >= 2
        text = "\n".join(page.extract_text() or "" for page in generated.pages)

    for column in (
        "S. No.",
        "Material Description",
        "Units",
        "Qty",
        "Unit Rate (in Rs)",
        "Amount (in Rs)",
    ):
        assert column in text
    assert "Total Amount (in Rs)" in text
    assert "21,75,050.00" in text
    assert "1. SCOPE OF THE CONTRACT" in text
    assert "20. ACKNOWLEDGEMENT" in text


def test_additive_migration_matches_models_and_compiles_for_supported_dialects():
    migration_path = (
        Path(__file__).parents[1]
        / "alembic"
        / "versions"
        / "purchase_order_20261204.py"
    )
    spec = spec_from_file_location("purchase_order_migration", migration_path)
    assert spec and spec.loader
    migration = module_from_spec(spec)
    spec.loader.exec_module(migration)

    engine = create_engine("sqlite://")
    with engine.begin() as connection:
        context = MigrationContext.configure(connection)
        with Operations.context(context):
            migration.upgrade()
        expected_tables = {
            "purchase_orders",
            "purchase_order_items",
            "purchase_order_suppliers",
            "purchase_order_company_settings",
            "purchase_order_assets",
        }
        assert expected_tables.issubset(set(Base.metadata.tables))
        inspector = __import__("sqlalchemy").inspect(connection)
        for table_name in expected_tables:
            actual_columns = {
                column["name"]: column
                for column in inspector.get_columns(table_name)
            }
            model_table = Base.metadata.tables[table_name]
            assert set(actual_columns) == set(model_table.columns.keys())
            for name, model_column in model_table.columns.items():
                actual_column = actual_columns[name]
                assert actual_column["nullable"] == model_column.nullable
                assert (
                    actual_column["type"].compile(dialect=engine.dialect)
                    == model_column.type.compile(dialect=engine.dialect)
                )

            expected_primary_key = tuple(
                column.name for column in model_table.primary_key.columns
            )
            actual_primary_key = tuple(
                inspector.get_pk_constraint(table_name)["constrained_columns"]
            )
            assert actual_primary_key == expected_primary_key

            expected_foreign_keys = {
                (
                    tuple(element.parent.name for element in constraint.elements),
                    constraint.elements[0].column.table.name,
                    tuple(element.column.name for element in constraint.elements),
                    constraint.ondelete,
                )
                for constraint in model_table.foreign_key_constraints
            }
            actual_foreign_keys = {
                (
                    tuple(foreign_key["constrained_columns"]),
                    foreign_key["referred_table"],
                    tuple(foreign_key["referred_columns"]),
                    foreign_key.get("options", {}).get("ondelete"),
                )
                for foreign_key in inspector.get_foreign_keys(table_name)
            }
            assert actual_foreign_keys == expected_foreign_keys

            expected_indexes = {
                index.name: tuple(column.name for column in index.columns)
                for index in model_table.indexes
            }
            actual_indexes = {
                index["name"]: tuple(index["column_names"])
                for index in inspector.get_indexes(table_name)
            }
            assert actual_indexes == expected_indexes

            expected_unique = {
                tuple(column.name for column in constraint.columns)
                for constraint in model_table.constraints
                if isinstance(constraint, UniqueConstraint)
            }
            actual_unique = {
                tuple(constraint["column_names"])
                for constraint in inspector.get_unique_constraints(table_name)
            }
            assert actual_unique == expected_unique

    for dialect in (mysql.dialect(), postgresql.dialect()):
        output = StringIO()
        context = MigrationContext.configure(
            dialect=dialect,
            opts={"as_sql": True, "output_buffer": output},
        )
        with Operations.context(context):
            migration.upgrade()
        sql = output.getvalue()
        assert "CREATE TABLE purchase_orders" in sql
        assert "CREATE TABLE purchase_order_assets" in sql
        assert "DROP TABLE" not in sql
        assert "JSONB" in sql if dialect.name == "postgresql" else "JSON" in sql
