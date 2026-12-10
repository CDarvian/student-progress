"""Check tracked paths and merge markers before accepting a change."""

import pathlib
import subprocess
import sys

tracked = subprocess.check_output(["git", "ls-files", "-z"]).decode().split("\0")
errors = []
for name in filter(None, tracked):
    p = pathlib.Path(name)
    if (
        (p.name.startswith(".env") and p.name != ".env.example")
        or any(
            part in {".venv", "__pycache__", "data", ".pytest_cache", ".ruff_cache"}
            for part in p.parts
        )
        or name == "lab2/deploy/lab.conf"
        or p.suffix in {".sqlite3", ".db", ".log", ".pyc", ".zip", ".secret"}
    ):
        errors.append(f"Локальный файл в Git: {name}")
    if p.is_file() and p.suffix in {".py", ".md", ".html", ".js", ".css", ".sql", ".yml"}:
        for line in p.read_text().splitlines():
            if line.startswith(("<<<<<<< ", "=======", ">>>>>>> ")):
                errors.append(f"Маркер конфликта: {name}")
if errors:
    print("\n".join(errors))
    sys.exit(1)
print("Локальные файлы и маркеры конфликтов в отслеживаемых файлах не найдены.")
