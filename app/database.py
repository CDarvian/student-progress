import sqlite3
from contextlib import contextmanager
from pathlib import Path


@contextmanager
def connect(path):
    # A request owns one connection; FastAPI may move sequential steps between threads.
    db = sqlite3.connect(path, timeout=10, check_same_thread=False)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def initialize(path):
    with connect(path) as db:
        db.executescript(Path(__file__).with_name("schema.sql").read_text())
