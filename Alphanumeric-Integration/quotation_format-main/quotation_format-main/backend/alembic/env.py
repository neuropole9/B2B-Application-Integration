
from logging.config import fileConfig
from alembic import context

from app.db.base import Base
from app.db.session import engine

# Import all existing SQLAlchemy models
from app.modules.users import models as user_models
from app.modules.projects import models as project_models
from app.modules.quotations import models as quotation_models
from app.modules.general_quotation import models as general_models
from app.modules.lighting_quotation import models as lighting_models
from app.modules.invoice import models as invoice_models
from app.modules.pingo_screens import models as pingo_screens_models
from app.modules.purchase_order import models as purchase_order_models

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def run_migrations_offline():
    context.configure(
        url=engine.url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online():
    with engine.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
