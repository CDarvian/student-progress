"""Container entry point: environment settings, migration job and instance identity."""

import os
import socket
import sys

import psycopg
from psycopg import sql
from psycopg.conninfo import make_conninfo


def configure():
    os.environ["APP_ENV_FILE"] = "/dev/null"
    os.environ["DATABASE_URL"] = make_conninfo(
        host=os.getenv("PGHOST", "db"),
        dbname=os.getenv("PGDATABASE", "progress"),
        user=os.getenv("PGUSER", "progress_app"),
        password=os.environ["PGPASSWORD"],
        connect_timeout=5,
    )


def migrate():
    from lab3.scripts.migrate import upgrade

    upgrade(os.environ["DATABASE_URL"])
    with psycopg.connect(os.environ["DATABASE_URL"]) as db:
        if not db.execute("SELECT 1 FROM pg_roles WHERE rolname='progress_app'").fetchone():
            db.execute("CREATE ROLE progress_app LOGIN")
        db.execute(
            sql.SQL("ALTER ROLE progress_app PASSWORD {}").format(
                sql.Literal(os.environ["APP_DB_PASSWORD"])
            )
        )
        db.execute("GRANT CONNECT ON DATABASE progress TO progress_app")
        db.execute("GRANT USAGE ON SCHEMA public TO progress_app")
        db.execute(
            "GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO progress_app"
        )
        db.execute("GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO progress_app")
    os.environ["PGUSER"] = "progress_app"
    os.environ["PGPASSWORD"] = os.environ["APP_DB_PASSWORD"]
    configure()
    from app.config import Settings
    from scripts.bootstrap_admin import bootstrap

    bootstrap(Settings.load())
    print("Migrations and administrator bootstrap completed", flush=True)


configure()
if __name__ == "__main__":
    if sys.argv[1:] != ["migrate"]:
        raise SystemExit("Expected migrate")
    migrate()
else:
    from app.main import app as application

    instance = os.getenv("INSTANCE_ID", socket.gethostname())

    async def app(scope, receive, send):
        async def identified(message):
            if message["type"] == "http.response.start":
                message["headers"].append((b"x-instance-id", instance.encode("ascii")))
            await send(message)

        await application(scope, receive, identified)
