from contextlib import contextmanager

import psycopg
from psycopg.rows import dict_row


@contextmanager
def connect(dsn):
    # Sequential dependency/handler steps can run in different FastAPI threads.
    with psycopg.connect(
        dsn,
        row_factory=dict_row,
        connect_timeout=3,
        options="-c statement_timeout=5000 -c lock_timeout=3000",
    ) as db:
        yield db
