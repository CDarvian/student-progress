"""Disposable database per lifecycle test; never drop the configured database."""

import os
import uuid

import psycopg
import pytest
from psycopg import sql
from psycopg.conninfo import make_conninfo


@pytest.fixture
def lifecycle_dsn():
    source = os.environ.get("TEST_DATABASE_URL")
    if not source:
        pytest.fail("TEST_DATABASE_URL is required")
    name = f"lifecycle_{uuid.uuid4().hex}_lab3_test"
    with psycopg.connect(source, autocommit=True) as admin:
        if not admin.info.dbname.endswith("_lab3_test"):
            pytest.fail("Only a disposable *_lab3_test database is permitted")
        admin.execute(sql.SQL("CREATE DATABASE {} TEMPLATE template0").format(sql.Identifier(name)))
    try:
        yield make_conninfo(source, dbname=name)
    finally:
        with psycopg.connect(source, autocommit=True) as admin:
            admin.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(name)))
