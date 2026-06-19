import os
from logging.config import fileConfig

from sqlalchemy import engine_from_config, pool
from alembic import context
from dotenv import load_dotenv

# Load .env so DATABASE_URL is available
load_dotenv()

# Alembic Config object — gives access to alembic.ini values
config = context.config

# Override sqlalchemy.url with value from .env
# This is why sqlalchemy.url is left blank in alembic.ini
config.set_main_option("sqlalchemy.url", os.environ["DATABASE_URL"])

# Set up Python logging from alembic.ini config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# ---------------------------------------------------------------
# Import ALL models here so Alembic can see them for autogenerate
# Every member adds their model import to this list
# ---------------------------------------------------------------
from app.models.base import Base

from app.models.user import User                                        # Member 1
from app.models.supplier import Supplier  
from app.models.product import Product    
from app.models.sku_master import SKUMaster
from app.models.inventory import Inventory 
from app.models.sales_transaction import SalesTransaction    
from app.models.demand_trend import DemandTrend
from app.models.audit_log import AuditLog
                        # Member 1
'''                              
from app.models.product import Product                                  # Member 2
from app.models.sku_master import SKUMaster                             # Member 2
from app.models.inventory import Inventory                              # Member 2
               # Member 3
                         # Member 3
from app.models.agent_run import AgentRun                               # Member 4
from app.models.policy_document import PolicyDocument                   # Member 5
from app.models.chatbot_message import ChatbotMessage                   # Member 5
from app.models.replenishment_notification import ReplenishmentNotification  # Member 6
from app.models.replenishment_order import ReplenishmentOrder           # Member 6
                               # Shared
'''

# This is what --autogenerate compares against your actual DB
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Run migrations without a live DB connection (generates SQL only)."""
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations against a live DB connection — the normal path."""
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()