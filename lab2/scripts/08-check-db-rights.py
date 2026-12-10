"""Run on APP: sudo -u vedomost /opt/vedomost/.venv/bin/python this_file.py"""

import os
import sys

sys.path.insert(0, "/opt/vedomost")
import psycopg

from app.config import Settings
from app.database import connect

os.environ["APP_ENV_FILE"] = "/etc/vedomost/app.env"
cfg = Settings.load()
with connect(cfg.database_url) as db:
    print("Подключение:", db.execute("SELECT current_user, current_database()").fetchone())
    r = db.execute(
        "SELECT rolsuper,rolcreatedb,rolcreaterole FROM pg_roles WHERE rolname=current_user"
    ).fetchone()
    assert not any(r.values()), r
    assert (
        db.execute(
            "SELECT has_database_privilege(current_user,current_database(),'CREATE') AS allowed"
        ).fetchone()["allowed"]
        is False
    )
    assert (
        db.execute(
            "SELECT has_schema_privilege(current_user,'public','CREATE') AS allowed"
        ).fetchone()["allowed"]
        is False
    )
    for table in ("users", "sessions", "groups", "students", "subjects", "enrollments", "grades"):
        for right in ("SELECT", "INSERT", "UPDATE", "DELETE"):
            assert db.execute(
                "SELECT has_table_privilege(current_user,%s,%s) AS allowed", (table, right)
            ).fetchone()["allowed"]
for sql in (
    "CREATE TABLE public.lab2_forbidden(id integer)",
    "DROP TABLE public.groups",
    "TRUNCATE public.groups",
):
    try:
        with connect(cfg.database_url) as db:
            db.execute(sql)
            # Roll back even if configuration is wrong: check must never mutate schema.
            db.rollback()
    except psycopg.errors.InsufficientPrivilege:
        print("Запрещено, как требуется:", sql)
    else:
        raise SystemExit("ОШИБКА: лишние права: " + sql)
print("Права соответствуют заданию.")
