
from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine, pool

from app.core.config import settings
from app.models.base import Base
import app.models.platform
import app.models.knowledge
from app.models.user import User
from app.models.ticket import Ticket
from app.models.feedback import TicketFeedback
from app.models.conversation import Conversation, ConversationMessage

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    database_url = settings.DATABASE_URL.replace(
        "+asyncpg", "+psycopg"
    ).replace("sqlite+aiosqlite:", "sqlite:")

    context.configure(
        url=database_url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    database_url = settings.DATABASE_URL.replace(
        "+asyncpg", "+psycopg"
    ).replace("sqlite+aiosqlite:", "sqlite:")

    connectable = create_engine(
        database_url,
        poolclass=pool.NullPool,
    )

    try:
        with connectable.connect() as connection:
            context.configure(
                connection=connection,
                target_metadata=target_metadata,
            )

            with context.begin_transaction():
                context.run_migrations()
    finally:
        connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
