"""Real clean/populated upgrades, constraints, rollback and destructive restore."""

import os
from pathlib import Path

import psycopg
import pytest

from lab3.scripts.backup import create, restore
from lab3.scripts.migrate import upgrade


def version(dsn):
    with psycopg.connect(dsn) as db:
        return db.execute("SELECT version_num FROM alembic_version").fetchone()[0]


def test_clean_database_and_repeat_upgrade(lifecycle_dsn):
    upgrade(lifecycle_dsn)
    upgrade(lifecycle_dsn)
    assert version(lifecycle_dsn) == "003"
    with psycopg.connect(lifecycle_dsn) as db:
        columns = db.execute(
            "SELECT column_name FROM information_schema.columns WHERE table_name='subjects'"
        ).fetchall()
        assert ("archived",) in columns
        assert db.execute("SELECT to_regclass('idx_grades_latest')").fetchone()[0]


def seed(dsn):
    with psycopg.connect(dsn) as db:
        db.execute(
            "INSERT INTO users(login,full_name,password_hash,role) "
            "VALUES ('teacher','Teacher','not-a-real-password','teacher')"
        )
        db.execute("INSERT INTO groups(name) VALUES ('migration-preserved')")
        db.execute(
            "INSERT INTO students(full_name,record_book,group_id) VALUES ('Student','001',1)"
        )
        db.execute("INSERT INTO subjects(name,semester,group_id,teacher_id) VALUES ('Math',1,1,1)")
        db.execute("INSERT INTO enrollments(student_id,subject_id) VALUES (1,1)")
        db.execute(
            "INSERT INTO grades(enrollment_id,assessment,value,attempt,graded_on,author_id) "
            "VALUES (1,'exam',2,1,'2026-01-01',1)"
        )


def test_upgrade_populated_baseline(lifecycle_dsn):
    upgrade(lifecycle_dsn, "001")
    seed(lifecycle_dsn)
    upgrade(lifecycle_dsn, "002")
    assert version(lifecycle_dsn) == "002"
    upgrade(lifecycle_dsn)
    with psycopg.connect(lifecycle_dsn) as db:
        assert db.execute("SELECT name,archived FROM subjects").fetchall() == [("Math", False)]
        assert db.execute("SELECT value,attempt FROM grades").fetchall() == [(2, 1)]
        assert db.execute("SELECT record_book FROM students").fetchall() == [("001",)]


def test_upgrade_existing_lab2_schema(lifecycle_dsn):
    # Existing Lab 2 has no alembic_version; baseline uses IF NOT EXISTS.
    with psycopg.connect(lifecycle_dsn) as db:
        db.execute(Path("lab3/migrations/initial.sql").read_text())
    seed(lifecycle_dsn)
    upgrade(lifecycle_dsn)
    assert version(lifecycle_dsn) == "003"
    with psycopg.connect(lifecycle_dsn) as db:
        assert db.execute("SELECT count(*) FROM grades").fetchone()[0] == 1


def snapshot(dsn):
    with psycopg.connect(dsn) as db:
        return {
            table: db.execute(query).fetchall()
            for table, query in {
                "users": "SELECT * FROM users ORDER BY id",
                "groups": "SELECT * FROM groups ORDER BY id",
                "students": "SELECT * FROM students ORDER BY id",
                "subjects": "SELECT * FROM subjects ORDER BY id",
                "enrollments": "SELECT * FROM enrollments ORDER BY id",
                "grades": "SELECT * FROM grades ORDER BY id",
                "sessions": "SELECT * FROM sessions ORDER BY token_hash",
                "version": "SELECT * FROM alembic_version",
            }.items()
        }


def test_backup_damage_restore_and_identity(lifecycle_dsn, tmp_path):
    upgrade(lifecycle_dsn)
    seed(lifecycle_dsn)
    before = snapshot(lifecycle_dsn)
    dump = tmp_path / "recovery.dump"
    create(lifecycle_dsn, dump)
    assert os.stat(dump).st_mode & 0o777 == 0o600
    with pytest.raises(FileExistsError):
        create(lifecycle_dsn, dump)
    with psycopg.connect(lifecycle_dsn) as db:
        db.execute("DELETE FROM grades")
        db.execute("UPDATE students SET full_name='DAMAGED'")
        db.execute("INSERT INTO groups(name) VALUES ('unwanted')")
    assert snapshot(lifecycle_dsn) != before
    restore(lifecycle_dsn, dump)
    assert snapshot(lifecycle_dsn) == before
    with psycopg.connect(lifecycle_dsn) as db:
        assert (
            db.execute("INSERT INTO groups(name) VALUES ('after-restore') RETURNING id").fetchone()[
                0
            ]
            == 2
        )
        with pytest.raises(psycopg.errors.CheckViolation):
            db.execute("UPDATE grades SET value=6")
    print(
        "Recovery drill: deleted grades and changed names restored; "
        "identities and constraints intact"
    )


def test_invalid_archive_leaves_database_unchanged(lifecycle_dsn, tmp_path):
    import subprocess

    upgrade(lifecycle_dsn)
    seed(lifecycle_dsn)
    before = snapshot(lifecycle_dsn)
    broken = tmp_path / "broken.dump"
    broken.write_bytes(b"invalid")
    with pytest.raises(subprocess.CalledProcessError):
        restore(lifecycle_dsn, broken)
    assert snapshot(lifecycle_dsn) == before


def test_failed_transaction_rolls_back(lifecycle_dsn):
    upgrade(lifecycle_dsn)
    with pytest.raises(psycopg.errors.UniqueViolation):
        with psycopg.connect(lifecycle_dsn) as db:
            db.execute("INSERT INTO groups(name) VALUES ('rollback'),('rollback')")
    with psycopg.connect(lifecycle_dsn) as db:
        assert db.execute("SELECT count(*) FROM groups").fetchone()[0] == 0
