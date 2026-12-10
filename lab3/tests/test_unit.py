"""Business rules exercised without HTTP or a running database."""

from datetime import date, timedelta

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from app.schemas import Grade, Group, Subject
from app.security import hash_password, token_hash, verify_password
from app.services import admin_only, validate_record


class Result:
    def __init__(self, rows):
        self.rows = rows

    def fetchone(self):
        return self.rows[0] if self.rows else None

    def fetchall(self):
        return self.rows


class GradeDB:
    """Deterministic repository boundary for the grade validation unit."""

    def __init__(self, attempts=(), teacher=7, archived=False):
        self.attempts = list(attempts)
        self.teacher = teacher
        self.archived = archived

    def execute(self, query, params=()):
        text = str(query)
        if "enrollments" in text:
            return Result([{"subject_id": 1}])
        if "subjects" in text:
            return Result([{"teacher_id": self.teacher, "archived": self.archived}])
        if "ORDER BY attempt" in text:
            return Result(self.attempts)
        raise AssertionError(text)


def payload(**changes):
    return {
        "enrollment_id": 1,
        "assessment": "exam",
        "value": 2,
        "attempt": 1,
        "graded_on": date.today().isoformat(),
        "comment": "",
        **changes,
    }


ADMIN = {"id": 1, "role": "admin"}
TEACHER = {"id": 7, "role": "teacher"}


@pytest.mark.parametrize("value", [2, 3, 4, 5])
@pytest.mark.parametrize("attempt", [1, 2, 3])
def test_grade_valid_boundaries(value, attempt):
    assert Grade(**payload(value=value, attempt=attempt)).value == value


@pytest.mark.parametrize(
    "changes",
    [
        {"value": 1},
        {"value": 6},
        {"value": True},
        {"value": "4"},
        {"attempt": 0},
        {"attempt": 4},
        {"attempt": True},
        {"assessment": "unknown"},
        {"enrollment_id": 0},
        {"graded_on": "2026-02-30"},
        {"extra": "x"},
        {"comment": "x" * 501},
    ],
)
def test_grade_rejects_invalid_input(changes):
    with pytest.raises(ValidationError):
        Grade(**payload(**changes))


@pytest.mark.parametrize("name", ["", " ", "x" * 121])
def test_group_rejects_empty_and_long_names(name):
    with pytest.raises(ValidationError):
        Group(name=name)


@pytest.mark.parametrize("semester", [0, 13, True])
def test_subject_semester_bounds(semester):
    with pytest.raises(ValidationError):
        Subject(name="Math", semester=semester, group_id=1, teacher_id=7)


def test_group_strips_whitespace():
    assert Group(name="  A  ").name == "A"


def test_admin_only():
    admin_only(ADMIN)
    with pytest.raises(HTTPException) as error:
        admin_only(TEACHER)
    assert error.value.status_code == 403


def test_today_is_allowed_tomorrow_is_rejected():
    validate_record(GradeDB(), "grades", payload(), TEACHER)
    with pytest.raises(HTTPException) as error:
        validate_record(
            GradeDB(),
            "grades",
            payload(graded_on=(date.today() + timedelta(days=1)).isoformat()),
            TEACHER,
        )
    assert error.value.status_code == 409


@pytest.mark.parametrize("previous_value", [3, 4, 5])
def test_retake_after_pass_is_forbidden(previous_value):
    previous = {"attempt": 1, "value": previous_value, "graded_on": date.today().isoformat()}
    with pytest.raises(HTTPException) as error:
        validate_record(GradeDB([previous]), "grades", payload(attempt=2), ADMIN)
    assert error.value.status_code == 409


def test_retake_after_failure_same_date_is_allowed():
    previous = {"attempt": 1, "value": 2, "graded_on": date.today().isoformat()}
    validate_record(GradeDB([previous]), "grades", payload(attempt=2), ADMIN)
    with pytest.raises(HTTPException):
        validate_record(GradeDB([previous]), "grades", payload(attempt=3), ADMIN)
    with pytest.raises(HTTPException):
        validate_record(GradeDB(), "grades", payload(attempt=2), ADMIN)
    with pytest.raises(HTTPException):
        validate_record(GradeDB([previous]), "grades", payload(), ADMIN)


def test_other_teacher_cannot_write():
    with pytest.raises(HTTPException) as error:
        validate_record(GradeDB(teacher=8), "grades", payload(), TEACHER)
    assert error.value.status_code == 403


def test_hashes_are_salted_and_password_is_checked():
    first, second = hash_password("example-password"), hash_password("example-password")
    assert first != second
    assert verify_password("example-password", first)
    assert not verify_password("wrong", first)
    assert token_hash("a") == token_hash("a")
    assert token_hash("a") != token_hash("b")


@pytest.mark.parametrize("user", [ADMIN, TEACHER])
def test_archived_subject_blocks_grade_write(user):
    with pytest.raises(HTTPException) as error:
        validate_record(GradeDB(archived=True), "grades", payload(), user)
    assert error.value.status_code == 409


@pytest.mark.parametrize("archived", ["true", 1, None])
def test_archive_status_is_strict_boolean(archived):
    with pytest.raises(ValidationError):
        Subject(name="Math", semester=1, group_id=1, teacher_id=7, archived=archived)
