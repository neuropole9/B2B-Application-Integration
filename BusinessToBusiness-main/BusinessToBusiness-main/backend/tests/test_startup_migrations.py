import importlib.util
from pathlib import Path

import pytest
import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations


MIGRATIONS = Path(__file__).resolve().parents[1] / "migrations" / "versions"


def run_revision(connection, filename):
    path = MIGRATIONS / filename
    spec = importlib.util.spec_from_file_location(path.stem, path)
    revision = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(revision)
    revision.op = Operations(MigrationContext.configure(connection))
    revision.upgrade()


def test_clerk_migration_adds_column_and_unique_index_to_legacy_schema(tmp_path):
    engine = sa.create_engine(f"sqlite:///{tmp_path / 'clerk-legacy.db'}")
    with engine.begin() as connection:
        connection.exec_driver_sql("CREATE TABLE users (id VARCHAR(36) PRIMARY KEY)")
        connection.exec_driver_sql("INSERT INTO users (id) VALUES ('preserved-user')")
        run_revision(connection, "0016_clerk_auth.py")
        inspector = sa.inspect(connection)
        column = next(column for column in inspector.get_columns("users") if column["name"] == "clerk_user_id")
        index = next(index for index in inspector.get_indexes("users") if index["name"] == "ix_users_clerk_user_id")
        assert isinstance(column["type"], sa.String)
        assert column["type"].length == 64
        assert column["nullable"]
        assert index["column_names"] == ["clerk_user_id"]
        assert index["unique"]
        assert connection.exec_driver_sql("SELECT id FROM users").scalar_one() == "preserved-user"
    engine.dispose()


def test_clerk_migration_accepts_existing_orm_column_and_unique_index(tmp_path):
    engine = sa.create_engine(f"sqlite:///{tmp_path / 'clerk-current.db'}")
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "CREATE TABLE users (id VARCHAR(36) PRIMARY KEY, clerk_user_id VARCHAR(64) NULL)"
        )
        connection.exec_driver_sql(
            "CREATE UNIQUE INDEX ix_users_clerk_user_id ON users (clerk_user_id)"
        )
        connection.exec_driver_sql(
            "INSERT INTO users (id, clerk_user_id) VALUES ('preserved-user', 'clerk-existing')"
        )
        run_revision(connection, "0016_clerk_auth.py")
        run_revision(connection, "0016_clerk_auth.py")
        assert connection.exec_driver_sql(
            "SELECT clerk_user_id FROM users WHERE id='preserved-user'"
        ).scalar_one() == "clerk-existing"
        assert len(sa.inspect(connection).get_indexes("users")) == 1
    engine.dispose()


def test_clerk_migration_rejects_incompatible_existing_column(tmp_path):
    engine = sa.create_engine(f"sqlite:///{tmp_path / 'clerk-invalid.db'}")
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "CREATE TABLE users (id VARCHAR(36) PRIMARY KEY, clerk_user_id VARCHAR(32) NULL)"
        )
        with pytest.raises(RuntimeError, match="nullable VARCHAR\\(64\\)"):
            run_revision(connection, "0016_clerk_auth.py")
    engine.dispose()


def test_nested_rooms_migration_repairs_fresh_schema_and_preserves_rows(tmp_path):
    engine = sa.create_engine(f"sqlite:///{tmp_path / 'rooms-legacy.db'}")
    with engine.begin() as connection:
        connection.exec_driver_sql("CREATE TABLE rooms (id VARCHAR(36) PRIMARY KEY)")
        connection.exec_driver_sql("INSERT INTO rooms (id) VALUES ('preserved-room')")
        run_revision(connection, "0017_nested_rooms.py")
        inspector = sa.inspect(connection)
        column = next(column for column in inspector.get_columns("rooms") if column["name"] == "parent_room_id")
        index = next(index for index in inspector.get_indexes("rooms") if index["name"] == "ix_rooms_parent_room_id")
        foreign_key = next(
            foreign_key
            for foreign_key in inspector.get_foreign_keys("rooms")
            if foreign_key["name"] == "fk_rooms_parent_room"
        )
        assert isinstance(column["type"], sa.String)
        assert column["type"].length == 36
        assert column["nullable"]
        assert index["column_names"] == ["parent_room_id"]
        assert not index["unique"]
        assert foreign_key["constrained_columns"] == ["parent_room_id"]
        assert foreign_key["referred_table"] == "rooms"
        assert foreign_key["referred_columns"] == ["id"]
        assert foreign_key["options"]["ondelete"].upper() == "SET NULL"
        assert connection.exec_driver_sql("SELECT id FROM rooms").scalar_one() == "preserved-room"
    engine.dispose()


def test_nested_rooms_migration_accepts_existing_column_index_and_foreign_key(tmp_path):
    engine = sa.create_engine(f"sqlite:///{tmp_path / 'rooms-current.db'}")
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "CREATE TABLE rooms (id VARCHAR(36) PRIMARY KEY, parent_room_id VARCHAR(36) NULL, "
            "CONSTRAINT fk_rooms_parent_room FOREIGN KEY(parent_room_id) REFERENCES rooms(id) ON DELETE SET NULL)"
        )
        connection.exec_driver_sql("CREATE INDEX ix_rooms_parent_room_id ON rooms (parent_room_id)")
        connection.exec_driver_sql("INSERT INTO rooms (id) VALUES ('preserved-room')")
        run_revision(connection, "0017_nested_rooms.py")
        run_revision(connection, "0017_nested_rooms.py")
        assert connection.exec_driver_sql("SELECT id FROM rooms").scalar_one() == "preserved-room"
        assert len(sa.inspect(connection).get_indexes("rooms")) == 1
        assert len(sa.inspect(connection).get_foreign_keys("rooms")) == 1
    engine.dispose()
