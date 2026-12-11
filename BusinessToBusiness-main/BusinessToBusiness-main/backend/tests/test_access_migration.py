"""Migration lifecycle uses isolated synthetic schemas; never production data."""
import importlib.util
from pathlib import Path
import pytest
import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations


def migration():
    path=Path(__file__).resolve().parents[1]/'migrations/versions/0012_customer_access_lifecycle.py'
    spec=importlib.util.spec_from_file_location('customer_lifecycle_migration',path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module


def old_schema(connection):
    for statement in [
        'CREATE TABLE users (id VARCHAR(36) PRIMARY KEY, email VARCHAR(255) UNIQUE NOT NULL, password_hash TEXT NOT NULL, must_change_password BOOLEAN NOT NULL)',
        'CREATE TABLE project_users (id VARCHAR(36) PRIMARY KEY, building_id VARCHAR(36), permissions JSON, status VARCHAR(32))',
        'CREATE TABLE rooms (id VARCHAR(36) PRIMARY KEY)',
        'CREATE TABLE customer_invitations (id VARCHAR(36) PRIMARY KEY, inquiry_id VARCHAR(36) NOT NULL)',
    ]: connection.exec_driver_sql(statement)


def test_upgrade_preserves_password_and_restricted_membership(tmp_path):
    engine=sa.create_engine(f'sqlite:///{tmp_path / "migration.db"}')
    with engine.begin() as connection:
        old_schema(connection)
        connection.exec_driver_sql("INSERT INTO users VALUES ('u','  Customer@EXAMPLE.COM  ','existing-hash',false)")
        connection.exec_driver_sql("INSERT INTO project_users VALUES ('m','restricted-building','[\"reports.view\"]','SUSPENDED')")
        module=migration();module.op=Operations(MigrationContext.configure(connection));module.upgrade()
        assert connection.exec_driver_sql('SELECT email,password_hash,auth_version FROM users').first()==('customer@example.com','existing-hash',0)
        assert connection.exec_driver_sql('SELECT building_id,permissions,status,workspace_scope FROM project_users').first()==('restricted-building','["reports.view"]','SUSPENDED',None)
        with pytest.raises(sa.exc.IntegrityError): connection.exec_driver_sql("INSERT INTO users (id,email,password_hash,must_change_password) VALUES ('other',' Customer@Example.com ','hash',false)")
        module.downgrade()
        assert connection.exec_driver_sql('SELECT password_hash FROM users').scalar()=='existing-hash'


def test_collision_aborts_before_schema_or_data_changes(tmp_path):
    engine=sa.create_engine(f'sqlite:///{tmp_path / "collision.db"}')
    with engine.begin() as connection:
        old_schema(connection)
        connection.exec_driver_sql("INSERT INTO users VALUES ('a','same@example.com','hash-a',false),('b',' SAME@EXAMPLE.COM ','hash-b',false)")
        module=migration();module.op=Operations(MigrationContext.configure(connection))
        with pytest.raises(RuntimeError,match='collisions'):module.upgrade()
        assert 'auth_version' not in {x['name'] for x in sa.inspect(connection).get_columns('users')}
        assert connection.exec_driver_sql('SELECT count(*) FROM users').scalar()==2
