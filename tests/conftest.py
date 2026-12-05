import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


@pytest.fixture
def client(tmp_path):
    cfg = Settings(str(tmp_path / "test.sqlite3"), "admin", "test-password-12345")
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
