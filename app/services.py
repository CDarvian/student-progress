from datetime import date

from fastapi import HTTPException
from psycopg import sql


def require_row(db, table, row_id):
    row = db.execute(
        sql.SQL("SELECT * FROM {} WHERE id=%s").format(sql.Identifier(table)), (row_id,)
    ).fetchone()
    if row is None:
        raise HTTPException(404, "Запись не найдена")
    return dict(row)


def admin_only(user):
    if user["role"] != "admin":
        raise HTTPException(403, "Доступно только администратору")


def check_subject_access(db, subject_id, user):
    subject = require_row(db, "subjects", subject_id)
    if user["role"] != "admin" and subject["teacher_id"] != user["id"]:
        raise HTTPException(403, "Вы не назначены преподавателем этой дисциплины")
    if subject["archived"]:
        raise HTTPException(409, "Дисциплина архивная; изменение оценок запрещено")


def validate_record(db, table, data, user, row_id=None):
    if table != "grades":
        admin_only(user)
    if table == "students" and row_id:
        old = require_row(db, table, row_id)
        if (
            old["group_id"] != data["group_id"]
            and db.execute("SELECT 1 FROM enrollments WHERE student_id=%s", (row_id,)).fetchone()
        ):
            raise HTTPException(409, "Нельзя менять группу студента с записями на дисциплины")
    if table == "subjects":
        teacher = require_row(db, "users", data["teacher_id"])
        if teacher["role"] != "teacher":
            raise HTTPException(409, "Назначьте пользователя с ролью преподавателя")
        if row_id:
            old = require_row(db, table, row_id)
            if (
                old["group_id"] != data["group_id"]
                and db.execute(
                    "SELECT 1 FROM enrollments WHERE subject_id=%s", (row_id,)
                ).fetchone()
            ):
                raise HTTPException(409, "Нельзя менять группу дисциплины с записями")
    if table == "enrollments":
        student = require_row(db, "students", data["student_id"])
        subject = require_row(db, "subjects", data["subject_id"])
        if subject["archived"]:
            raise HTTPException(409, "Нельзя записывать студента на архивную дисциплину")
        if student["group_id"] != subject["group_id"]:
            raise HTTPException(409, "Студент и дисциплина должны относиться к одной группе")
        if (
            row_id
            and db.execute("SELECT 1 FROM grades WHERE enrollment_id=%s", (row_id,)).fetchone()
        ):
            raise HTTPException(409, "Нельзя менять запись с выставленными оценками")
    if table == "grades":
        enrollment = require_row(db, "enrollments", data["enrollment_id"])
        check_subject_access(db, enrollment["subject_id"], user)
        if row_id:
            old = require_row(db, table, row_id)
            old_enrollment = require_row(db, "enrollments", old["enrollment_id"])
            check_subject_access(db, old_enrollment["subject_id"], user)
            if any(old[k] != data[k] for k in ("enrollment_id", "assessment", "attempt")):
                raise HTTPException(409, "Нельзя менять принадлежность и номер попытки оценки")
        if data["graded_on"] > date.today().isoformat():
            raise HTTPException(409, "Дата оценки не может быть в будущем")
        attempts = db.execute(
            "SELECT * FROM grades WHERE enrollment_id=%s AND assessment=%s AND id<>%s "
            "ORDER BY attempt",
            (data["enrollment_id"], data["assessment"], row_id or 0),
        ).fetchall()
        if any(a["attempt"] >= data["attempt"] for a in attempts):
            raise HTTPException(409, "Уже есть эта или более поздняя попытка")
        if data["attempt"] != len(attempts) + 1:
            raise HTTPException(409, "Попытки должны идти последовательно, начиная с 1")
        if attempts:
            previous = attempts[-1]
            if previous["value"] != 2:
                raise HTTPException(409, "Пересдача разрешена только после оценки 2")
            if data["graded_on"] < previous["graded_on"]:
                raise HTTPException(409, "Дата пересдачи раньше предыдущей попытки")
