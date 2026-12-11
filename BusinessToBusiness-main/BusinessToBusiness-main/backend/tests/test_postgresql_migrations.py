"""Real PostgreSQL regression checks; each case uses its own temporary schema.

Set MIGRATION_TEST_DATABASE_URL to a disposable PostgreSQL database. The test
role must be allowed to create schemas. No existing tables are modified.
"""
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import uuid

import pytest
import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations


BACKEND = Path(__file__).resolve().parents[1]


@pytest.fixture
def migration_database():
    url = os.environ.get("MIGRATION_TEST_DATABASE_URL")
    if not url:
        pytest.skip("MIGRATION_TEST_DATABASE_URL is required for real PostgreSQL tests")
    schema = "migration_test_" + uuid.uuid4().hex
    admin = sa.create_engine(url)
    with admin.begin() as conn:
        conn.execute(sa.text(f'CREATE SCHEMA "{schema}"'))
    scoped_url = sa.engine.make_url(url).update_query_dict({"options": f"-csearch_path={schema}"})
    engine = sa.create_engine(scoped_url)
    try:
        yield engine, scoped_url.render_as_string(hide_password=False)
    finally:
        engine.dispose()
        with admin.begin() as conn:
            conn.execute(sa.text(f'DROP SCHEMA "{schema}" CASCADE'))
        admin.dispose()


def migrate(url):
    env = dict(os.environ, DATABASE_URL=url, ENVIRONMENT="development",
               BOOTSTRAP_ADMIN_EMAIL="", BOOTSTRAP_ADMIN_PASSWORD="")
    result = subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"],
                            cwd=BACKEND, env=env, capture_output=True, text=True)
    # Avoid printing the connection URL or credentials on failure.
    assert result.returncode == 0, result.stdout + result.stderr


def run_revision_0008(conn):
    path = BACKEND / "migrations/versions/0008_application_isolation_catalogue_media_invitations.py"
    spec = importlib.util.spec_from_file_location("regression_revision_0008", path)
    revision = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(revision)
    with Operations.context(MigrationContext.configure(conn)):
        revision.upgrade()


def constraints(conn):
    inspector = sa.inspect(conn)
    return {
        table: {
            kind: sorted(item["name"] for item in getattr(inspector, method)(table))
            for kind, method in [("checks", "get_check_constraints"),
                                 ("uniques", "get_unique_constraints"),
                                 ("fks", "get_foreign_keys")]
        }
        for table in ("inquiries", "products", "categories", "product_media", "product_spec_definitions")
    }


def test_postgresql_fresh_install_reaches_head(migration_database):
    engine, url = migration_database
    migrate(url)
    with engine.connect() as conn:
        assert conn.scalar(sa.text("SELECT version_num FROM alembic_version")) == "0017"
        users = sa.inspect(conn)
        clerk_column = next(column for column in users.get_columns("users") if column["name"] == "clerk_user_id")
        clerk_index = next(index for index in users.get_indexes("users") if index["name"] == "ix_users_clerk_user_id")
        assert isinstance(clerk_column["type"], sa.String)
        assert clerk_column["type"].length == 64
        assert clerk_column["nullable"]
        assert clerk_index["column_names"] == ["clerk_user_id"]
        assert clerk_index["unique"]
        room_columns = {column["name"] for column in users.get_columns("rooms")}
        assert "parent_room_id" in room_columns
        assert any(
            foreign_key["constrained_columns"] == ["parent_room_id"]
            and foreign_key["referred_table"] == "rooms"
            and (foreign_key.get("options") or {}).get("ondelete", "").upper() == "SET NULL"
            for foreign_key in users.get_foreign_keys("rooms")
        )
        for table in ("inquiries", "products", "categories"):
            checks = sa.inspect(conn).get_check_constraints(table)
            assert sum(item["name"] == f"ck_{table}_application" for item in checks) == 1
        assert "product_models" in sa.inspect(conn).get_table_names()


def test_postgresql_existing_constraints_are_not_duplicated(migration_database):
    engine, url = migration_database
    migrate(url)
    with engine.begin() as conn:
        before = constraints(conn)
        run_revision_0008(conn)
        assert constraints(conn) == before


def test_postgresql_missing_legacy_constraints_are_restored(migration_database):
    engine, url = migration_database
    migrate(url)
    from app.models import Category
    category_id = uuid.uuid4().hex
    targets = {
        "inquiries": {"checks": True, "fk_columns": [["linked_inquiry_id"]]},
        "products": {"checks": True},
        "categories": {"checks": True, "unique_columns": [["workspace", "parent_id", "name"]]},
        "product_media": {"fk_columns": [["uploaded_by"]], "unique_columns": [["storage_provider", "provider_file_id"]]},
        "product_spec_definitions": {"fk_columns": [["product_family_id"]], "unique_columns": [["workspace", "category_id", "product_family_id", "spec_key"]]},
    }
    with engine.begin() as conn:
        conn.execute(sa.insert(Category.__table__).values(
            id=category_id, workspace="LIGHTING", name="Preserved migration fixture",
            slug="preserved-migration-fixture"))
        before = dict(conn.execute(sa.select(Category.__table__).where(
            Category.__table__.c.id == category_id)).mappings().one())
        for table, target in targets.items():
            inspector = sa.inspect(conn)
            names = []
            if target.get("checks"):
                names.append(f"ck_{table}_application")
            names.extend(item["name"] for item in inspector.get_foreign_keys(table)
                         if item["constrained_columns"] in target.get("fk_columns", []))
            names.extend(item["name"] for item in inspector.get_unique_constraints(table)
                         if item["column_names"] in target.get("unique_columns", []))
            for name in names:
                quoted = conn.dialect.identifier_preparer.quote(name)
                conn.execute(sa.text(f'ALTER TABLE "{table}" DROP CONSTRAINT {quoted}'))
        # Exercise the upgrade branch, rather than just fresh metadata creation.
        conn.execute(sa.text("UPDATE alembic_version SET version_num='0007'"))
    migrate(url)
    with engine.connect() as conn:
        inspector = sa.inspect(conn)
        after = dict(conn.execute(sa.select(Category.__table__).where(
            Category.__table__.c.id == category_id)).mappings().one())
        assert after == before
        assert conn.scalar(sa.text("SELECT version_num FROM alembic_version")) == "0017"
        for table, target in targets.items():
            if target.get("checks"):
                assert f"ck_{table}_application" in {item["name"] for item in inspector.get_check_constraints(table)}
            for columns in target.get("fk_columns", []):
                assert any(item["constrained_columns"] == columns for item in inspector.get_foreign_keys(table))
            for columns in target.get("unique_columns", []):
                assert any(item["column_names"] == columns for item in inspector.get_unique_constraints(table))
