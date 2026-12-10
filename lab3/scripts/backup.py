"""Custom-format PostgreSQL snapshots; restore atomically into the selected database."""

import argparse
import os
import shutil

# fixed PostgreSQL utilities, no shell; QUALITY_POLICY.md
import subprocess  # nosec B404
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from psycopg.conninfo import conninfo_to_dict, make_conninfo


def pg_environment(dsn):
    env = os.environ.copy()
    # Ignore inherited libpq settings, especially a different database or service.
    for key in list(env):
        if key.startswith("PG"):
            del env[key]
    names = dict(
        [
            ("host", "PGHOST"),
            ("port", "PGPORT"),
            ("user", "PGUSER"),
            ("password", "PGPASSWORD"),
            ("dbname", "PGDATABASE"),
            ("sslmode", "PGSSLMODE"),
            ("sslrootcert", "PGSSLROOTCERT"),
            ("sslcert", "PGSSLCERT"),
            ("sslkey", "PGSSLKEY"),
        ]
    )
    values = conninfo_to_dict(dsn)
    unsupported = set(values) - set(names)
    if unsupported:
        raise ValueError(f"Unsupported backup connection options: {sorted(unsupported)}")
    env.update({names[key]: value for key, value in values.items()})
    env["PGCONNECT_TIMEOUT"] = "5"
    return env


def run_pg(program, args, dsn, **kwargs):
    executable = shutil.which(program)
    if executable is None:
        raise RuntimeError(f"Install PostgreSQL client: {program}")
    # Executable is resolved from the operator's PATH; arguments never use a shell.
    # resolved pg utility, argument array; QUALITY_POLICY.md
    subprocess.run(  # nosec B603
        [executable, *args], env=pg_environment(dsn), check=True, **kwargs
    )


def create(dsn, filename):
    path = Path(filename)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "wb") as output:
            run_pg("pg_dump", ["--format=custom", "--no-owner"], dsn, stdout=output)
    except BaseException:
        path.unlink(missing_ok=True)
        raise


def restore(dsn, filename):
    path = Path(filename).resolve(strict=True)
    # Archive validation happens before making changes to the destination.
    run_pg("pg_restore", ["--list", str(path)], dsn, stdout=subprocess.DEVNULL)
    with psycopg.connect(dsn) as db:
        target = make_conninfo(dbname=db.info.dbname)
    run_pg(
        "pg_restore",
        [
            "--dbname",
            target,
            "--clean",
            "--if-exists",
            "--single-transaction",
            "--exit-on-error",
            "--no-owner",
            str(path),
        ],
        dsn,
    )
    with psycopg.connect(dsn) as db:
        db.execute("SELECT count(*) FROM alembic_version").fetchone()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["create", "restore"])
    parser.add_argument("file", help="Explicit dump path; existing files are never overwritten")
    args = parser.parse_args()
    if not args.file:
        parser.error("Specify FILE=lab3/backups/name.dump")
    load_dotenv(os.getenv("APP_ENV_FILE", ".env"))
    {"create": create, "restore": restore}[args.action](
        os.getenv("MIGRATION_DATABASE_URL") or os.environ["DATABASE_URL"], args.file
    )
    print(f"{args.action}: completed")
