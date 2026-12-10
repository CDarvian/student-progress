"""Create a standalone ZIP from an explicit allowlist, without local data or secrets."""

import hashlib
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[2]
DESTINATION = ROOT / "student-progress-lab2.zip"
files = [
    ROOT / name
    for name in (
        "README.md",
        "requirements.txt",
        "requirements-dev.txt",
        "pyproject.toml",
        "run.py",
        "schema.dbml",
        ".env.example",
        ".gitignore",
    )
]
for directory in ("app", "scripts", "tests", "docs", "lab2", ".github"):
    for file in (ROOT / directory).rglob("*"):
        if (
            file.is_file()
            and not file.is_symlink()
            and "__pycache__" not in file.parts
            and file.name not in {"lab.conf", ".DS_Store"}
            and not file.name.startswith(".env")
            and file.suffix
            in {
                ".py",
                ".sh",
                ".sql",
                ".md",
                ".html",
                ".css",
                ".js",
                ".service",
                ".example",
                ".yml",
                ".yaml",
                ".txt",
                ".docx",
            }
        ):
            files.append(file)
required = {
    "app/main.py",
    "app/schema.sql",
    "requirements.txt",
    "scripts/__init__.py",
    "scripts/bootstrap_admin.py",
    "scripts/seed_demo.py",
    "lab2/README.html",
    "lab2/deploy/vedomost.service",
    "lab2/deploy/lab.conf.example",
    "lab2/scripts/common.sh",
    "lab2/scripts/04-db.sh",
    "lab2/scripts/05-app.sh",
}
assert required <= {file.relative_to(ROOT).as_posix() for file in files}, "Incomplete bundle"
manifest = []
with ZipFile(DESTINATION, "w", compression=ZIP_DEFLATED) as archive:
    for file in sorted(set(files)):
        data = file.read_bytes()
        name = "student-progress-lab2/" + file.relative_to(ROOT).as_posix()
        archive.writestr(name, data)
        manifest.append(f"{hashlib.sha256(data).hexdigest()}  {name}")
    archive.writestr("student-progress-lab2/MANIFEST.sha256", "\n".join(manifest) + "\n")
    assert archive.testzip() is None
checksum = hashlib.sha256(DESTINATION.read_bytes()).hexdigest()
DESTINATION.with_suffix(".zip.sha256").write_text(f"{checksum}  {DESTINATION.name}\n")
print(f"{DESTINATION} ({DESTINATION.stat().st_size:,} bytes; {len(files)} files)")
print("SHA256:", checksum)
