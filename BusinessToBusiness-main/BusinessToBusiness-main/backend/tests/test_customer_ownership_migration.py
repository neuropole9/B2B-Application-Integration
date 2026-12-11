"""Revision 0014 backfills customer ownership without breaking SQLite verification."""
import importlib.util
from pathlib import Path
import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations


def test_0014_customer_owner_backfill(tmp_path):
    engine = sa.create_engine(f'sqlite:///{tmp_path / "customer-owner.db"}')
    with engine.begin() as connection:
        connection.exec_driver_sql('CREATE TABLE users (id VARCHAR(36) PRIMARY KEY)')
        connection.exec_driver_sql('CREATE TABLE customers (id VARCHAR(36) PRIMARY KEY, company_name VARCHAR(180))')
        connection.exec_driver_sql('CREATE TABLE projects (id VARCHAR(36) PRIMARY KEY, customer_id VARCHAR(36), owner_id VARCHAR(36))')
        connection.exec_driver_sql("INSERT INTO users VALUES ('a'),('b')")
        connection.exec_driver_sql("INSERT INTO customers VALUES ('c1','One'),('c2','Two')")
        connection.exec_driver_sql("INSERT INTO projects VALUES ('p1','c1','b'),('p2','c1','a')")
        path = Path(__file__).resolve().parents[1] / 'migrations/versions/0014_customer_ownership_hardening.py'
        spec = importlib.util.spec_from_file_location('customer_owner_migration', path)
        module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
        module.op = Operations(MigrationContext.configure(connection))
        module.upgrade()
        assert connection.exec_driver_sql("SELECT created_by_id FROM customers WHERE id='c1'").scalar() == 'a'
        assert connection.exec_driver_sql("SELECT created_by_id FROM customers WHERE id='c2'").scalar() is None
        module.upgrade()
