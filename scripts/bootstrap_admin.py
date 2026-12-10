"""One-time DML bootstrap, executed as the unprivileged service user."""

from app.config import Settings
from app.database import connect
from app.security import hash_password


def bootstrap(cfg):
    with connect(cfg.database_url) as db:
        db.execute("SELECT pg_advisory_xact_lock(202601)")
        db.execute(
            "INSERT INTO users(login,full_name,password_hash,role) VALUES(%s,%s,%s,%s) "
            "ON CONFLICT(login) DO NOTHING",
            (cfg.admin_login, "Администратор", hash_password(cfg.admin_password), "admin"),
        )


if __name__ == "__main__":
    bootstrap(Settings.load())
    print("Администратор создан или уже существует; пароль существующего не изменён.")
