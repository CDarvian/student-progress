from tests.test_app import grade


def test_debt_filter_after_retake(admin, records):
    path = "/api/reports/progress?debts_only=true"
    assert admin.get(path).json() == []
    first = grade(records)
    assert admin.post("/api/grades", json=first).status_code == 201
    assert [row["student_id"] for row in admin.get(path).json()] == [records["student"]]
    assert admin.post("/api/grades", json={**first, "attempt": 2, "value": 4}).status_code == 201
    assert admin.get(path).json() == []


def test_release_metrics(client, monkeypatch):
    monkeypatch.setenv("APP_REVISION", "test-revision")
    assert client.get("/api/version").json() == {"revision": "test-revision"}
    body = client.get("/metrics").text
    assert "progress_database_up 1" in body
    assert "progress_grades 0" in body
    assert "progress_requests_total 1" in body
