"""Insert fictional demo records; run from project root: python -m scripts.seed_demo."""

from app.config import Settings
from app.database import connect, initialize
from app.security import hash_password


def seed(settings):
    initialize(settings.database_path)
    with connect(settings.database_path) as db:
        if not db.execute("SELECT 1 FROM users WHERE role=?", ("admin",)).fetchone():
            db.execute(
                "INSERT INTO users(login,full_name,password_hash,role) VALUES(?,?,?,?)",
                (
                    settings.admin_login,
                    "Администратор",
                    hash_password(settings.admin_password),
                    "admin",
                ),
            )
        # Teacher has a random unusable-for-demo password; set up real teaching accounts in the UI.
        import secrets

        db.execute(
            "INSERT OR IGNORE INTO users(login,full_name,password_hash,role) VALUES(?,?,?,?)",
            (
                "demo.teacher",
                "Анна Сергеевна Волкова",
                hash_password(secrets.token_urlsafe(32)),
                "teacher",
            ),
        )
        teacher = db.execute("SELECT id FROM users WHERE login=?", ("demo.teacher",)).fetchone()[0]
        db.execute("INSERT OR IGNORE INTO groups(name) VALUES(?)", ("241-301",))
        db.execute("INSERT OR IGNORE INTO groups(name) VALUES(?)", ("241-302",))
        group = db.execute("SELECT id FROM groups WHERE name=?", ("241-301",)).fetchone()[0]
        for name, book in [
            ("Александра Смирнова", "DEMO-001"),
            ("Михаил Соколов", "DEMO-002"),
            ("Дарья Кузнецова", "DEMO-003"),
        ]:
            db.execute(
                "INSERT OR IGNORE INTO students(full_name,record_book,group_id) VALUES(?,?,?)",
                (name, book, group),
            )
        for title in ("Методология и практики DevOps", "Базы данных"):
            db.execute(
                "INSERT OR IGNORE INTO subjects(name,semester,group_id,teacher_id) VALUES(?,?,?,?)",
                (title, 3, group, teacher),
            )
        students = db.execute("SELECT id FROM students WHERE record_book LIKE 'DEMO-%'").fetchall()
        subjects = db.execute("SELECT id FROM subjects WHERE group_id=?", (group,)).fetchall()
        for student in students:
            for subject in subjects:
                db.execute(
                    "INSERT OR IGNORE INTO enrollments(student_id,subject_id) VALUES(?,?)",
                    (student[0], subject[0]),
                )
        entries = db.execute(
            "SELECT e.id FROM enrollments e JOIN students s ON s.id=e.student_id "
            "WHERE s.record_book LIKE 'DEMO-%' ORDER BY e.id"
        ).fetchall()
        for i, entry in enumerate(entries[:4]):
            db.execute(
                "INSERT OR IGNORE INTO grades(enrollment_id,assessment,value,attempt,"
                "graded_on,comment,author_id) VALUES(?,?,?,?,?,?,?)",
                (
                    entry[0],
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
                "SELECT value FROM grades WHERE enrollment_id=? "
                "AND assessment='exam' AND attempt=1",
                (entries[0][0],),
            ).fetchone()[0]
            == 2
        ):
            db.execute(
                "INSERT OR IGNORE INTO grades(enrollment_id,assessment,value,attempt,"
                "graded_on,comment,author_id) VALUES(?,?,?,?,?,?,?)",
                (entries[0][0], "exam", 4, 2, "2026-01-12", "Успешная пересдача", teacher),
            )


if __name__ == "__main__":
    seed(Settings.load())
    print("Вымышленные демоданные добавлены. Вход администратором из .env.")
