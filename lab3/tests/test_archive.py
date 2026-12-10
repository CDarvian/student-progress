"""Archive behavior over real HTTP, authorization and PostgreSQL persistence."""

from tests.conftest import admin, client, postgres_dsn, records
from tests.test_app import grade

# Explicit fixture exports let this separate suite reuse the original API setup.
__all__ = ["admin", "client", "postgres_dsn", "records"]


def subject_body(admin, records):
    row = admin.get(f"/api/subjects/{records['subject']}").json()
    row.pop("id")
    return row


def test_subject_archive(admin, records):
    path = f"/api/subjects/{records['subject']}"
    body = subject_body(admin, records)
    assert body["archived"] is False
    first = admin.post("/api/grades", json=grade(records))
    assert first.status_code == 201
    grade_path = f"/api/grades/{first.json()['id']}"
    body["archived"] = True
    assert admin.put(path, json=body).json()["archived"] is True
    assert admin.get(grade_path).status_code == 200
    assert admin.get("/api/reports/progress").json()[0]["debt_count"] == 1
    assert admin.post("/api/grades", json={**grade(records), "attempt": 2}).status_code == 409
    assert admin.put(grade_path, json={**grade(records), "value": 4}).status_code == 409
    assert admin.delete(grade_path).status_code == 409
    student = admin.post(
        "/api/students",
        json={
            "full_name": "New",
            "record_book": "ARCH",
            "group_id": records["group"],
        },
    ).json()["id"]
    assert (
        admin.post(
            "/api/enrollments",
            json={
                "student_id": student,
                "subject_id": records["subject"],
            },
        ).status_code
        == 409
    )
    # An older client editing the name must not implicitly unarchive the subject.
    legacy = {key: value for key, value in body.items() if key != "archived"}
    legacy["name"] = "Renamed"
    assert admin.put(path, json=legacy).json()["archived"] is True
    assert admin.post("/api/grades", json={**grade(records), "attempt": 2}).status_code == 409
    body["archived"] = False
    assert admin.put(path, json=body).status_code == 200
    assert admin.put(grade_path, json={**grade(records), "value": 3}).status_code == 200
    assert admin.delete(grade_path).status_code == 204
    assert admin.post("/api/grades", json=grade(records)).status_code == 201


def test_teacher_cannot_archive(admin, records):
    body = subject_body(admin, records)
    response = admin.post(
        "/api/auth/login",
        json={
            "login": "teacher",
            "password": "teacher-password-123",
        },
    )
    admin.headers["X-CSRF-Token"] = response.json()["csrf_token"]
    assert (
        admin.put(
            f"/api/subjects/{records['subject']}", json={**body, "archived": True}
        ).status_code
        == 403
    )
    assert admin.get(f"/api/subjects/{records['subject']}").json()["archived"] is False
