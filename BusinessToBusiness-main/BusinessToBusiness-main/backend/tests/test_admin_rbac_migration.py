"""Revision 0013 upgrades a pre-existing 0012 ownership schema."""
import importlib.util
from pathlib import Path
import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations


def test_existing_0012_upgrade_and_idempotence(tmp_path, monkeypatch):
    from app.config import settings
    monkeypatch.setattr(settings, 'bootstrap_admin_email', 'a@example.com')
    engine = sa.create_engine(f'sqlite:///{tmp_path / "admin-migration.db"}')
    with engine.begin() as connection:
        connection.exec_driver_sql('CREATE TABLE users (id VARCHAR(36) PRIMARY KEY, role VARCHAR(32), created_at DATETIME, email VARCHAR(255))')
        connection.exec_driver_sql('CREATE TABLE project_users (id VARCHAR(36) PRIMARY KEY, user_id VARCHAR(36), created_by VARCHAR(36), created_at DATETIME)')
        connection.exec_driver_sql("INSERT INTO users VALUES ('a','ADMIN','2025-01-01','a@example.com'),('b','ADMIN','2025-02-01','b@example.com'),('u','USER','2025-03-01','u@example.com')")
        connection.exec_driver_sql("INSERT INTO project_users VALUES ('m','u','b','2025-03-01')")
        path = Path(__file__).resolve().parents[1] / 'migrations/versions/0013_admin_rbac_account_invitations.py'
        spec = importlib.util.spec_from_file_location('admin_rbac_migration', path)
        module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
        module.op = Operations(MigrationContext.configure(connection))
        module.upgrade()
        assert connection.exec_driver_sql("SELECT created_by_id FROM users WHERE id='u'").scalar() == 'b'
        assert connection.exec_driver_sql("SELECT role FROM users WHERE id='b'").scalar() == 'ADMIN'
        assert 'account_invitations' in sa.inspect(connection).get_table_names()
        module.upgrade()
        assert connection.exec_driver_sql("SELECT COUNT(*) FROM users WHERE role='SUPER_ADMIN'").scalar() == 1
