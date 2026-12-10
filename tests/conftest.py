import os

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg import sql
from psycopg.conninfo import make_conninfo

from app.config import Settings
from app.main import create_app
from app.security import hash_password
from lab3.scripts.migrate import upgrade


@pytest.fixture(scope="session")
def postgres_dsn():
    dsn = os.environ.get("TEST_DATABASE_URL")
    if not dsn:
        pytest.fail("Задайте TEST_DATABASE_URL отдельной тестовой БД; см. lab3/README.md")
    with psycopg.connect(dsn, autocommit=True) as db:
        if not db.info.dbname.endswith("_lab3_test"):
            pytest.fail("Имя тестовой БД должно заканчиваться _lab3_test")
        db.execute("DROP SCHEMA public CASCADE")
        db.execute("CREATE SCHEMA public")
    upgrade(dsn)
    with psycopg.connect(dsn, autocommit=True) as db:
        db.execute(
            "DO $$ BEGIN IF NOT EXISTS (SELECT FROM pg_roles WHERE "
            "rolname='lab2_test_app') THEN CREATE ROLE lab2_test_app LOGIN "
            "PASSWORD 'test-only-password'; END IF; END $$"
        )
        db.execute(
            sql.SQL("GRANT CONNECT ON DATABASE {} TO lab2_test_app").format(
                sql.Identifier(db.info.dbname)
            )
        )
        db.execute("REVOKE ALL ON SCHEMA public FROM PUBLIC")
        db.execute("GRANT USAGE ON SCHEMA public TO lab2_test_app")
        db.execute(
            "GRANT SELECT,INSERT,UPDATE,DELETE ON ALL TABLES IN SCHEMA public TO lab2_test_app"
        )
        db.execute("GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO lab2_test_app")
    return dsn


@pytest.fixture
def client(postgres_dsn):
    with psycopg.connect(postgres_dsn) as db:
        db.execute(
            "TRUNCATE users,groups,students,subjects,enrollments,grades,sessions "
            "RESTART IDENTITY CASCADE"
        )
        db.execute(
            "INSERT INTO users(login,full_name,password_hash,role) VALUES(%s,%s,%s,%s)",
            ("admin", "Администратор", hash_password("test-password-12345"), "admin"),
        )
    cfg = Settings(
        make_conninfo(postgres_dsn, user="lab2_test_app", password="test-only-password"),
        "admin",
        "test-password-12345",
    )
    with TestClient(create_app(cfg)) as c:
        yield c


@pytest.fixture
def admin(client):
    r = client.post("/api/auth/login", json={"login": "admin", "password": "test-password-12345"})
    assert r.status_code == 200
    assert "httponly" in r.headers["set-cookie"].lower()
    assert "samesite=strict" in r.headers["set-cookie"].lower()
    client.headers["X-CSRF-Token"] = r.json()["csrf_token"]
    return client


@pytest.fixture
def records(admin):
    def post(path, body):
        r = admin.post("/api/" + path, json=body)
        assert r.status_code == 201, r.text
        return r.json()["id"]

    teacher = post(
        "users",
        {"login": "teacher", "full_name": "Преподаватель", "password": "teacher-password-123"},
    )
    group = post("groups", {"name": "241-001"})
    student = post(
        "students", {"full_name": "Иван Иванов", "record_book": "001", "group_id": group}
    )
    subject = post(
        "subjects", {"name": "DevOps", "semester": 3, "group_id": group, "teacher_id": teacher}
    )
    enrollment = post("enrollments", {"student_id": student, "subject_id": subject})
    return dict(
        teacher=teacher, group=group, student=student, subject=subject, enrollment=enrollment
    )
