"""Run Alembic with an explicit DSN; never put credentials in configuration files."""

import os
from pathlib import Path

import psycopg
from alembic import command
from alembic.config import Config
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.engine import URL
from sqlalchemy.pool import NullPool

ROOT = Path(__file__).resolve().parents[2]


def upgrade(dsn, revision="head"):
    config = Config(str(ROOT / "lab3/alembic.ini"))
    engine = create_engine(
        URL.create("postgresql+psycopg"),
        creator=lambda: psycopg.connect(dsn),
        poolclass=NullPool,
    )
    try:
        with engine.begin() as connection:
            # Serialize initial installs and upgrades from competing operators.
            connection.exec_driver_sql("SELECT pg_advisory_xact_lock(202603)")
            config.attributes["connection"] = connection
            command.upgrade(config, revision)
    finally:
        engine.dispose()


if __name__ == "__main__":
    load_dotenv(os.getenv("APP_ENV_FILE", ".env"))
    upgrade(os.getenv("MIGRATION_DATABASE_URL") or os.environ["DATABASE_URL"])
    print("Database migrated to head")
