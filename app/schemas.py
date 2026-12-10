from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Id = Annotated[int, Field(gt=0, strict=True)]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Login(Input):
    login: Text
    password: str = Field(min_length=1, max_length=256)


class User(Input):
    login: Text
    full_name: Text
    password: str = Field(min_length=12, max_length=256)
    role: Literal["admin", "teacher"] = "teacher"


class Group(Input):
    name: Text


class Student(Input):
    full_name: Text
    record_book: Text
    group_id: Id


class Subject(Input):
    archived: bool = Field(default=False, strict=True)
    name: Text
    semester: int = Field(ge=1, le=12, strict=True)
    group_id: Id
    teacher_id: Id


class Enrollment(Input):
    student_id: Id
    subject_id: Id


class Grade(Input):
    enrollment_id: Id
    assessment: Literal["exam", "test", "coursework"]
    value: int = Field(ge=2, le=5, strict=True)
    attempt: int = Field(ge=1, le=3, strict=True)
    graded_on: date
    comment: str = Field(default="", max_length=500)
