"""Insert fictional demo records; run from project root: python -m scripts.seed_demo."""

from app.config import Settings
from app.database import connect
from app.security import hash_password
from scripts.bootstrap_admin import bootstrap


def seed(settings):
    bootstrap(settings)
    with connect(settings.database_url) as db:
        db.execute("SELECT pg_advisory_xact_lock(202602)")
        # Teacher has a random unusable-for-demo password; set up real teaching accounts in the UI.
        import secrets

        db.execute(
            "INSERT INTO users(login,full_name,password_hash,role) VALUES(%s,%s,%s,%s) "
            "ON CONFLICT DO NOTHING",
            (
                "demo.teacher",
                "Анна Сергеевна Волкова",
                hash_password(secrets.token_urlsafe(32)),
                "teacher",
            ),
        )
        teacher = db.execute("SELECT id FROM users WHERE login=%s", ("demo.teacher",)).fetchone()[
            "id"
        ]
        db.execute("INSERT INTO groups(name) VALUES(%s) ON CONFLICT DO NOTHING", ("241-301",))
        db.execute("INSERT INTO groups(name) VALUES(%s) ON CONFLICT DO NOTHING", ("241-302",))
        group = db.execute("SELECT id FROM groups WHERE name=%s", ("241-301",)).fetchone()["id"]
        for name, book in [
            ("Александра Смирнова", "DEMO-001"),
            ("Михаил Соколов", "DEMO-002"),
            ("Дарья Кузнецова", "DEMO-003"),
        ]:
            db.execute(
                "INSERT INTO students(full_name,record_book,group_id) VALUES(%s,%s,%s) "
                "ON CONFLICT DO NOTHING",
                (name, book, group),
            )
        for title in ("Методология и практики DevOps", "Базы данных"):
            db.execute(
                "INSERT INTO subjects(name,semester,group_id,teacher_id) "
                "VALUES(%s,%s,%s,%s) ON CONFLICT DO NOTHING",
                (title, 3, group, teacher),
            )
        students = db.execute("SELECT id FROM students WHERE record_book LIKE 'DEMO-%'").fetchall()
        subjects = db.execute("SELECT id FROM subjects WHERE group_id=%s", (group,)).fetchall()
        for student in students:
            for subject in subjects:
                db.execute(
                    "INSERT INTO enrollments(student_id,subject_id) VALUES(%s,%s) ON "
                    "CONFLICT DO NOTHING",
                    (student["id"], subject["id"]),
                )
        entries = db.execute(
            "SELECT e.id FROM enrollments e JOIN students s ON s.id=e.student_id "
            "WHERE s.record_book LIKE 'DEMO-%' ORDER BY e.id"
        ).fetchall()
        for i, entry in enumerate(entries[:4]):
            db.execute(
                "INSERT INTO grades(enrollment_id,assessment,value,attempt,"
                "graded_on,comment,author_id) VALUES(%s,%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING",
                (
                    entry["id"],
                    "exam",
                    [2, 5, 4, 3][i],
                    1,
                    "2026-01-10",
                    "Вымышленные данные для демонстрации",
                    teacher,
                ),
            )
        if (
            entries
            and db.execute(
                "SELECT value FROM grades WHERE enrollment_id=%s "
                "AND assessment='exam' AND attempt=1",
                (entries[0]["id"],),
            ).fetchone()["value"]
            == 2
        ):
            db.execute(
                "INSERT INTO grades(enrollment_id,assessment,value,attempt,"
                "graded_on,comment,author_id) VALUES(%s,%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING",
                (entries[0]["id"], "exam", 4, 2, "2026-01-12", "Успешная пересдача", teacher),
            )


if __name__ == "__main__":
    seed(Settings.load())
    print("Вымышленные демоданные добавлены. Вход администратором из .env.")
