from tests.test_app import grade


def test_report_requires_auth(client):
    assert client.get("/api/reports/progress").status_code == 401


def test_latest_attempt_and_ungraded_enrollment(admin, records):
    payload = grade(records)
    for body in [
        payload,
        {**payload, "attempt": 2, "value": 4},
        {**payload, "assessment": "test", "value": 5},
    ]:
        assert admin.post("/api/grades", json=body).status_code == 201
    second = admin.post(
        "/api/students",
        json={"full_name": "Без оценок", "record_book": "EMPTY", "group_id": records["group"]},
    ).json()["id"]
    admin.post("/api/enrollments", json={"student_id": second, "subject_id": records["subject"]})
    rows = admin.get("/api/reports/progress").json()
    graded = next(r for r in rows if r["student_id"] == records["student"])
    empty = next(r for r in rows if r["student_id"] == second)
    assert (graded["average"], graded["assessed_count"], graded["debt_count"]) == (4.5, 2, 0)
    assert (empty["average"], empty["assessed_count"], empty["debt_count"]) == (None, 0, 0)
    assert (
        admin.post("/api/grades", json={**payload, "assessment": "coursework"}).status_code == 201
    )
    graded = next(
        r
        for r in admin.get("/api/reports/progress").json()
        if r["student_id"] == records["student"]
    )
    assert (graded["average"], graded["debt_count"]) == (3.67, 1)


def test_report_filters(admin, records):
    assert (
        len(
            admin.get(
                "/api/reports/progress", params={"group_id": records["group"], "semester": 3}
            ).json()
        )
        == 1
    )
    assert admin.get("/api/reports/progress", params={"semester": 4}).json() == []
    assert admin.get("/api/reports/progress", params={"group_id": 999}).status_code == 404
    assert admin.get("/api/reports/progress", params={"semester": 13}).status_code == 422
    assert admin.get("/api/reports/progress", params={"group_id": -1}).status_code == 422
