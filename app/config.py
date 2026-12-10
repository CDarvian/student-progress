import os
from dataclasses import dataclass

from dotenv import load_dotenv


@dataclass
class Settings:
    database_url: str
    admin_login: str
    admin_password: str
    cookie_secure: bool = False
    session_hours: int = 8
    log_level: str = "INFO"

    @classmethod
    def load(cls):
        load_dotenv(os.getenv("APP_ENV_FILE", ".env"))
        password = os.getenv("ADMIN_PASSWORD", "")
        if len(password) < 12:
            raise RuntimeError("Задайте ADMIN_PASSWORD длиной не менее 12 символов в .env")
        path = os.environ["DATABASE_URL"]
        return cls(
            path,
            os.getenv("ADMIN_LOGIN", "admin"),
            password,
            os.getenv("COOKIE_SECURE", "false").lower() == "true",
            int(os.getenv("SESSION_HOURS", "8")),
            os.getenv("LOG_LEVEL", "INFO"),
        )
