"""Add one-level parent-child room hierarchy.

Revision ID: 0017
Revises: 0016
"""
from alembic import op
import sqlalchemy as sa

revision = "0017"
down_revision = "0016"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if not inspector.has_table("rooms"):
        raise RuntimeError("Cannot migrate nested rooms: rooms table does not exist")

    columns = {column["name"]: column for column in inspector.get_columns("rooms")}
    if "parent_room_id" not in columns:
        columns["parent_room_id"] = None
    else:
        column = columns["parent_room_id"]
        if not isinstance(column["type"], sa.String) or column["type"].length != 36 or not column["nullable"]:
            raise RuntimeError(
                "Cannot migrate nested rooms: rooms.parent_room_id must be nullable VARCHAR(36)"
            )

    indexes = inspector.get_indexes("rooms")
    named_index = next((index for index in indexes if index["name"] == "ix_rooms_parent_room_id"), None)
    if named_index and (
        named_index.get("column_names") != ["parent_room_id"] or named_index.get("unique")
    ):
        raise RuntimeError(
            "Cannot migrate nested rooms: ix_rooms_parent_room_id has an incompatible definition"
        )
    has_index = named_index is not None or any(
        index.get("column_names") == ["parent_room_id"] and not index.get("unique")
        for index in indexes
    )

    foreign_keys = inspector.get_foreign_keys("rooms")
    named_foreign_key = next(
        (foreign_key for foreign_key in foreign_keys if foreign_key.get("name") == "fk_rooms_parent_room"),
        None,
    )
    def is_expected_foreign_key(foreign_key):
        return (
            foreign_key.get("constrained_columns") == ["parent_room_id"]
            and foreign_key.get("referred_table") == "rooms"
            and foreign_key.get("referred_columns") == ["id"]
            and (foreign_key.get("options") or {}).get("ondelete", "").upper() == "SET NULL"
        )

    has_foreign_key = any(is_expected_foreign_key(foreign_key) for foreign_key in foreign_keys)
    if named_foreign_key and not is_expected_foreign_key(named_foreign_key):
        raise RuntimeError(
            "Cannot migrate nested rooms: fk_rooms_parent_room has an incompatible definition"
        )
    if any(
        foreign_key.get("constrained_columns") == ["parent_room_id"]
        and not is_expected_foreign_key(foreign_key)
        for foreign_key in foreign_keys
    ):
        raise RuntimeError(
            "Cannot migrate nested rooms: parent_room_id has an incompatible foreign key"
        )

    if columns["parent_room_id"] is None or not has_index or not has_foreign_key:
        with op.batch_alter_table("rooms") as batch:
            if columns["parent_room_id"] is None:
                batch.add_column(sa.Column("parent_room_id", sa.String(length=36), nullable=True))
            if not has_index:
                batch.create_index("ix_rooms_parent_room_id", ["parent_room_id"], unique=False)
            if not has_foreign_key:
                batch.create_foreign_key(
                    "fk_rooms_parent_room", "rooms", ["parent_room_id"], ["id"], ondelete="SET NULL"
                )


def downgrade():
    with op.batch_alter_table("rooms") as batch:
        batch.drop_constraint("fk_rooms_parent_room", type_="foreignkey")
        batch.drop_index("ix_rooms_parent_room_id")
        batch.drop_column("parent_room_id")
