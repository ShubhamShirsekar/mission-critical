from logging.config import fileConfig
from sqlalchemy import engine_from_config
from sqlalchemy import pool
import os

from alembic import context

# this is the Alembic Config object, which provides
# access to the values within the .ini file.
config = context.config

# Interpret the config file for logging.
# This line sets up loggers basically.
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# add model metadata here for 'autogenerate'
# target_metadata = None

# other configuration that we need to apply to the HEAD branch
# config.set_main_option('process_revision_operation', None)


def run_migrations_offline():
    """Run migrations in 'offline' mode.

    This is used to generate the migration script without
    connecting to a database.

    """
    url = config.get_main_option("sqlalchemy.url")
    context.configure(url=url, target_metadata=None, literal_bornit=True)

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online():
    """Run migrations in 'online' mode.

    In this mode we need to connect to the database
    and run migrations against it.

    """
    connectable = engine_from_config(
        config.get_section(config.config_ini_section),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection, target_metadata=None, render_as_batch=True
        )

        with context.begin_transaction():
            context.run_migrations()
