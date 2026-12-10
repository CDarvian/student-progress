import logging
from datetime import date, timedelta

from app.database import connect


def grade(records, **changes):
    return dict(
        enrollment_id=records["enrollment"],
        assessment="exam",
        value=2,
        attempt=1,
        graded_on="2026-01-10",
        **changes,
    )


def test_health_and_authentication(client):
    assert client.get("/api/health").json()["database"] == "ok"
    assert client.get("/api/students").status_code == 401
    assert (
        client.post("/api/auth/login", json={"login": "admin", "password": "wrong"}).status_code
        == 401
    )
    assert client.get("/").status_code == 200
    assert client.get("/static/app.js").status_code == 200


def test_cookie_csrf_logout_and_password_storage(admin):
    cfg = admin.app.state.settings
    with connect(cfg.database_url) as db:
        assert (
            db.execute("SELECT password_hash FROM users").fetchone()["password_hash"]
            != cfg.admin_password
        )
    assert admin.cookies.get("session")
    admin.headers.pop("X-CSRF-Token")
    assert admin.post("/api/groups", json={"name": "X"}).status_code == 403
    admin.headers["X-CSRF-Token"] = admin.get("/api/auth/me").json()["csrf_token"]
    assert admin.post("/api/auth/logout").status_code == 204
    assert admin.get("/api/students").status_code == 401


def test_crud_integrity_and_validation(admin, records):
    student = admin.get(f"/api/students/{records['student']}").json()
    student.pop("id")
    student["full_name"] = "Пётр Иванов"
    assert admin.put(f"/api/students/{records['student']}", json=student).status_code == 200
    assert admin.post("/api/groups", json={"name": "241-001"}).status_code == 409
    assert admin.post("/api/groups", json={"name": "   "}).status_code == 422
    assert admin.post("/api/students", json={**student, "group_id": 999}).status_code == 409
    assert admin.get("/api/students/999").status_code == 404
    assert admin.delete(f"/api/groups/{records['group']}").status_code == 409
    assert admin.post("/api/grades", json={**grade(records), "value": 6}).status_code == 422
    assert admin.post("/api/grades", json={**grade(records), "value": True}).status_code == 422
    assert admin.post("/api/grades", json={**grade(records), "unexpected": "x"}).status_code == 422
    group = admin.post("/api/groups", json={"name": "Удалить"}).json()["id"]
    assert admin.delete(f"/api/groups/{group}").status_code == 204


def test_enrollment_group_and_transfer_rules(admin, records):
    other = admin.post("/api/groups", json={"name": "Другая группа"}).json()["id"]
    student = admin.post(
        "/api/students", json={"full_name": "Другой", "record_book": "002", "group_id": other}
    ).json()["id"]
    assert (
        admin.post(
            "/api/enrollments", json={"student_id": student, "subject_id": records["subject"]}
        ).status_code
        == 409
    )
    assert (
        admin.put(
            f"/api/students/{records['student']}",
            json={"full_name": "Иван", "record_book": "001", "group_id": other},
        ).status_code
        == 409
    )


def test_retake_sequence_and_history(admin, records):
    payload = grade(records)
    assert admin.post("/api/grades", json={**payload, "attempt": 2}).status_code == 409
    first = admin.post("/api/grades", json=payload)
    assert first.status_code == 201
    assert admin.post("/api/grades", json=payload).status_code == 409
    assert (
        admin.post(
            "/api/grades", json={**payload, "attempt": 2, "graded_on": "2026-01-09"}
        ).status_code
        == 409
    )
    second = admin.post("/api/grades", json={**payload, "attempt": 2, "value": 4})
    assert second.status_code == 201
    assert admin.post("/api/grades", json={**payload, "attempt": 3}).status_code == 409
    assert admin.delete(f"/api/grades/{first.json()['id']}").status_code == 409
    assert (
        admin.put(f"/api/grades/{first.json()['id']}", json={**payload, "value": 5}).status_code
        == 409
    )
    assert admin.delete(f"/api/grades/{second.json()['id']}").status_code == 204
    assert admin.delete(f"/api/grades/{first.json()['id']}").status_code == 204


def test_future_date_and_max_attempt(admin, records):
    payload = grade(records)
    assert (
        admin.post(
            "/api/grades",
            json={**payload, "graded_on": (date.today() + timedelta(days=1)).isoformat()},
        ).status_code
        == 409
    )
    for attempt in (1, 2, 3):
        assert admin.post("/api/grades", json={**payload, "attempt": attempt}).status_code == 201
    assert admin.post("/api/grades", json={**payload, "attempt": 4}).status_code == 422
    assert admin.delete(f"/api/enrollments/{records['enrollment']}").status_code == 409


def test_teacher_permissions(admin, records):
    other_teacher = admin.post(
        "/api/users",
        json={"login": "other", "full_name": "Другой", "password": "other-password-123"},
    ).json()["id"]
    other_subject = admin.post(
        "/api/subjects",
        json={
            "name": "Математика",
            "semester": 3,
            "group_id": records["group"],
            "teacher_id": other_teacher,
        },
    ).json()["id"]
    other_enrollment = admin.post(
        "/api/enrollments", json={"student_id": records["student"], "subject_id": other_subject}
    ).json()["id"]
    other_grade = admin.post(
        "/api/grades", json={**grade(records), "enrollment_id": other_enrollment}
    ).json()["id"]
    r = admin.post("/api/auth/login", json={"login": "teacher", "password": "teacher-password-123"})
    admin.headers["X-CSRF-Token"] = r.json()["csrf_token"]
    assert admin.get("/api/students").status_code == 200
    assert admin.post("/api/groups", json={"name": "Нельзя"}).status_code == 403
    assert (
        admin.post(
            "/api/users", json={"login": "x", "full_name": "x", "password": "password-12345"}
        ).status_code
        == 403
    )
    assert admin.post("/api/grades", json=grade(records)).status_code == 201
    assert (
        admin.post(
            "/api/grades", json={**grade(records), "enrollment_id": other_enrollment}
        ).status_code
        == 403
    )
    assert admin.delete(f"/api/grades/{other_grade}").status_code == 403
    assert admin.put(f"/api/grades/{other_grade}", json=grade(records)).status_code == 403


def test_errors_are_logged_without_credentials(client, caplog):
    with caplog.at_level(logging.INFO, logger="progress"):
        r = client.post(
            "/api/auth/login", json={"login": "admin", "password": "super-secret-input"}
        )
    assert r.status_code == 401
    assert r.headers["x-request-id"]
    assert "status=401" in caplog.text
    assert "super-secret-input" not in caplog.text


def test_persistence(admin, records):
    from fastapi.testclient import TestClient

    from app.main import create_app

    with TestClient(create_app(admin.app.state.settings)) as restarted:
        restarted.post(
            "/api/auth/login", json={"login": "admin", "password": "test-password-12345"}
        )
        assert restarted.get("/api/students").json()[0]["id"] == records["student"]


def test_session_expiry(admin):
    with connect(admin.app.state.settings.database_url) as db:
        db.execute("UPDATE sessions SET expires_at=0")
    assert admin.get("/api/auth/me").status_code == 401


def test_parallel_browser_reads(admin, records):
    from concurrent.futures import ThreadPoolExecutor

    paths = ["groups", "students", "subjects", "enrollments", "grades", "users"] * 5
    with ThreadPoolExecutor(max_workers=6) as pool:
        responses = list(pool.map(lambda path: admin.get("/api/" + path), paths))
    assert all(r.status_code == 200 for r in responses)


def test_parallel_duplicate_attempt(admin, records):
    from concurrent.futures import ThreadPoolExecutor

    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = list(
            pool.map(lambda _: admin.post("/api/grades", json=grade(records)), range(2))
        )
    assert sorted(r.status_code for r in responses) == [201, 409]


def test_database_failure_has_safe_response(admin, tmp_path, caplog):
    admin.app.state.settings.database_url = (
        "host=127.0.0.1 port=1 dbname=unavailable connect_timeout=1"
    )
    with caplog.at_level(logging.INFO, logger="progress"):
        health = admin.get("/api/health")
        failed = admin.get("/api/students")
    assert health.status_code == 503
    assert health.json() == {"status": "error", "database": "error"}
    assert failed.status_code == 500
    assert failed.json()["detail"] == "Внутренняя ошибка"
    assert failed.json()["request_id"] == failed.headers["X-Request-ID"]
    assert "Traceback" not in failed.text
    assert "unhandled_error" in caplog.text


def test_runtime_cannot_change_schema(admin):
    import psycopg
    import pytest

    for sql in (
        "CREATE TABLE public.forbidden(id integer)",
        "DROP TABLE public.groups",
        "TRUNCATE public.groups",
    ):
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            with connect(admin.app.state.settings.database_url) as db:
                db.execute(sql)


def test_health_recovers_without_app_restart(admin):
    original = admin.app.state.settings.database_url
    admin.app.state.settings.database_url = (
        "host=127.0.0.1 port=1 dbname=unavailable connect_timeout=1"
    )
    assert admin.get("/api/health").status_code == 503
    admin.app.state.settings.database_url = original
    assert admin.get("/api/health").status_code == 200


def test_bootstrap_admin_is_repeatable(admin, monkeypatch):
    import runpy

    monkeypatch.setenv("DATABASE_URL", admin.app.state.settings.database_url)
    monkeypatch.setenv("ADMIN_PASSWORD", "new-test-password-12345")
    for _ in range(2):
        runpy.run_module("scripts.bootstrap_admin", run_name="__main__")
    with connect(admin.app.state.settings.database_url) as db:
        assert db.execute("SELECT count(*) AS n FROM users WHERE role='admin'").fetchone()["n"] == 1
    assert (
        admin.post(
            "/api/auth/login", json={"login": "admin", "password": "test-password-12345"}
        ).status_code
        == 200
    )


def test_demo_seed_is_repeatable(admin):
    from scripts.seed_demo import seed

    cfg = admin.app.state.settings
    seed(cfg)
    with connect(cfg.database_url) as db:
        before = {
            table: db.execute(f"SELECT COUNT(*) AS n FROM {table}").fetchone()["n"]
            for table in ("users", "groups", "students", "subjects", "enrollments", "grades")
        }
    seed(cfg)
    with connect(cfg.database_url) as db:
        after = {
            table: db.execute(f"SELECT COUNT(*) AS n FROM {table}").fetchone()["n"]
            for table in before
        }
        assert before == after
        first = db.execute("SELECT enrollment_id FROM grades WHERE attempt=2").fetchone()[
            "enrollment_id"
        ]
        db.execute("DELETE FROM grades WHERE enrollment_id=%s AND attempt=2", (first,))
        db.execute("UPDATE grades SET value=5 WHERE enrollment_id=%s", (first,))
    seed(cfg)
    with connect(cfg.database_url) as db:
        assert (
            db.execute(
                "SELECT COUNT(*) AS n FROM grades WHERE enrollment_id=%s AND attempt=2", (first,)
            ).fetchone()["n"]
            == 0
        )
