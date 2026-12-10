"""Container gate and guarded operations; run from the repository root."""

import argparse
import hashlib
import json
import os
import platform
import secrets
import shutil
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

from lab4.policy import HERE, ROOT, check

REPORTS = ROOT / "lab4/reports"
RECEIPT = REPORTS / "passed.json"
ENV_FILE = HERE / ".env"


def run(args, *, data=None, capture=True, env=None):
    result = subprocess.run(
        args,
        input=data,
        stdout=subprocess.PIPE if capture else None,
        stderr=subprocess.PIPE if capture else None,
        env=env,
        check=False,
    )
    if result.returncode:
        # Never print compose config or environment: it contains runtime passwords.
        message = (result.stderr or b"").decode(errors="replace")
        raise RuntimeError(f"Command failed ({result.returncode}): {args[0:3]}\n{message}")
    return result.stdout or b""


def fingerprint():
    paths = list((ROOT / "app").rglob("*")) + list((ROOT / "lab3/migrations").rglob("*"))
    paths += list(HERE.rglob("*")) + [
        ROOT / "Makefile",
        ROOT / "lab3/alembic.ini",
        ROOT / "lab3/scripts/migrate.py",
        ROOT / "scripts/bootstrap_admin.py",
    ]
    digest = hashlib.sha256()
    for path in sorted(set(paths)):
        if path.is_relative_to(REPORTS) or path.is_relative_to(HERE / "backups"):
            continue
        if path.is_file() and "__pycache__" not in path.parts and path.suffix != ".pyc":
            digest.update(str(path.relative_to(ROOT)).encode())
            digest.update(path.read_bytes())
    return digest.hexdigest()


def initialize(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as out:
        for key in ("POSTGRES_PASSWORD", "APP_DB_PASSWORD", "ADMIN_PASSWORD"):
            out.write(f"{key}={secrets.token_urlsafe(32)}\n")
        out.write("HTTP_PORT=8080\n")
    print(
        f"Created local settings: {path.relative_to(ROOT) if path.is_relative_to(ROOT) else path}"
    )


class Stack:
    def __init__(self, project, envfile, tag="lab4", port=None):
        self.project = project
        self.envfile = envfile
        # Ignore inherited Compose overrides and interpolation values.
        self.env = {
            k: v
            for k, v in os.environ.items()
            if not k.startswith("COMPOSE_")
            and k
            not in {
                "APP_IMAGE_TAG",
                "HTTP_PORT",
                "POSTGRES_PASSWORD",
                "APP_DB_PASSWORD",
                "ADMIN_PASSWORD",
            }
        }
        self.env["APP_IMAGE_TAG"] = tag
        if port is not None:
            self.env["HTTP_PORT"] = str(port)

    def compose(self, *args, data=None, capture=True):
        return run(
            [
                "docker",
                "compose",
                "--project-name",
                self.project,
                "--env-file",
                str(self.envfile),
                "-f",
                str(HERE / "compose.yaml"),
                *args,
            ],
            data=data,
            capture=capture,
            env=self.env,
        )

    def sql(self, query, service="db"):
        return (
            self.compose(
                "exec",
                "-T",
                service,
                "psql",
                "-X",
                "-v",
                "ON_ERROR_STOP=1",
                "-U",
                "progress_owner",
                "-d",
                "progress",
                "-Atc",
                query,
            )
            .decode()
            .strip()
        )

    def snapshot(self, service="db"):
        tables = (
            "users sessions groups students subjects enrollments grades alembic_version".split()
        )
        return {
            table: self.sql(
                "SELECT coalesce(json_agg(t ORDER BY row_to_json(t)::text)::text,'[]') "
                f"FROM {table} t",
                service,
            )
            for table in tables
        }

    def url(self):
        binding = self.inspect("nginx")["NetworkSettings"]["Ports"]["8080/tcp"][0]
        return f"http://127.0.0.1:{binding['HostPort']}"

    def inspect(self, service):
        cid = self.compose("ps", "-aq", service).decode().strip()
        return json.loads(run(["docker", "inspect", cid]))[0]


def request(url, payload=None, cookie=None):
    headers = {"Content-Type": "application/json"}
    if cookie:
        headers["Cookie"] = cookie
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode() if payload else None, headers=headers
    )
    with urllib.request.urlopen(req, timeout=25) as response:
        return json.loads(response.read()), response.headers


def wait_ready(url):
    # Existing Nginx may retain the old container IP until its 5s DNS TTL expires.
    # This wait is only for deployment convergence; failover requests never retry here.
    deadline = time.monotonic() + 30
    while True:
        try:
            body, _ = request(url + "/api/health")
            if body.get("database") == "ok":
                return
        except (urllib.error.URLError, TimeoutError):
            pass
        if time.monotonic() >= deadline:
            raise RuntimeError("Proxy did not become ready within 30s after deployment")
        time.sleep(1)


def gate():
    if os.sys.flags.optimize:
        raise RuntimeError("Python optimization is forbidden: assertions must remain enabled")
    RECEIPT.unlink(missing_ok=True)
    check()
    checked_sources = fingerprint()
    run([os.sys.executable, "-m", "unittest", "lab4.test_policy"], capture=False)
    if platform.system() != "Linux":
        raise RuntimeError("Full container-check must run on the Linux VM (not the macOS host)")
    if shutil.which("docker") is None:
        raise RuntimeError("Docker Engine and Compose v2 are required on the Linux VM")
    run(["docker", "compose", "version"], capture=False)
    run(["docker", "info", "--format", "{{.OSType}}"], capture=False)
    started = time.time()
    REPORTS.mkdir(parents=True, exist_ok=True)
    events = []

    def passed(message):
        print(f"PASS: {message}", flush=True)
        events.append(message)

    with tempfile.TemporaryDirectory(prefix="lab4-check-") as directory:
        envfile = Path(directory) / ".env"
        initialize(envfile)
        project = "lab4check" + secrets.token_hex(4)
        stack = Stack(project, envfile, tag=project + "-v1", port=0)
        try:
            stack.compose("config", "--quiet")
            stack.compose("build", "--pull", capture=False)
            stack.compose("up", "-d", "--wait", "--wait-timeout", "180", capture=False)
            url = stack.url()
            wait_ready(url)
            passed("Linux build, healthy startup and migrations")
            for service in ("db", "app1", "app2", "nginx"):
                state = stack.inspect(service)
                assert state["Config"]["User"].split(":")[0] not in {"", "0", "root"}
                uid = stack.compose("exec", "-T", service, "id", "-u").decode().strip()
                assert uid != "0"
                proc = stack.compose("exec", "-T", service, "cat", "/proc/1/status").decode()
                uid_line = next(line for line in proc.splitlines() if line.startswith("Uid:"))
                assert all(value != "0" for value in uid_line.split()[1:])
                assert state["HostConfig"]["Memory"] > 0 and state["HostConfig"]["NanoCpus"] > 0
                assert state["State"]["Health"]["Status"] == "healthy"
                assert state["HostConfig"]["LogConfig"]["Config"] == {
                    "max-size": "10m",
                    "max-file": "3",
                }
                if service != "nginx":
                    assert not any(state["NetworkSettings"]["Ports"].values())
            passed("Non-root PID 1, healthchecks, resource limits, only proxy published")
            nodes = {request(url + "/api/health")[1]["X-Instance-ID"] for _ in range(12)}
            assert nodes == {"app1", "app2"}, nodes
            settings = dict(line.split("=", 1) for line in envfile.read_text().splitlines())
            image_id = stack.inspect("app1")["Image"]
            image_metadata = run(["docker", "image", "inspect", image_id])
            history = run(["docker", "history", "--no-trunc", image_id])
            for key in ("POSTGRES_PASSWORD", "APP_DB_PASSWORD", "ADMIN_PASSWORD"):
                assert settings[key].encode() not in image_metadata + history
            stack.compose(
                "exec",
                "-T",
                "app1",
                "python",
                "-c",
                "from pathlib import Path; assert not list(Path('/opt/progress').rglob('.env*'))",
            )
            passed("Runtime secrets absent from image metadata/history and image filesystem")
            password = settings["ADMIN_PASSWORD"]
            _, headers = request(url + "/api/auth/login", {"login": "admin", "password": password})
            cookie = headers["Set-Cookie"].split(";", 1)[0]
            for _ in range(4):
                request(url + "/api/auth/me", cookie=cookie)
            passed("Round-robin instance headers and shared database sessions")
            marker = "container-check-" + secrets.token_hex(8)
            stack.sql(f"""
                WITH g AS (INSERT INTO groups(name) VALUES('{marker}') RETURNING id),
                t AS (INSERT INTO users(login,full_name,password_hash,role)
                    SELECT 'container_teacher','Test Teacher',password_hash,'teacher'
                    FROM users WHERE login='admin' RETURNING id),
                s AS (INSERT INTO students(full_name,record_book,group_id)
                    SELECT 'Test Student','container-001',id FROM g RETURNING id),
                subject AS (INSERT INTO subjects(name,semester,group_id,teacher_id)
                    SELECT 'Containers',1,g.id,t.id FROM g,t RETURNING id),
                e AS (INSERT INTO enrollments(student_id,subject_id)
                    SELECT s.id,subject.id FROM s,subject RETURNING id)
                INSERT INTO grades(enrollment_id,assessment,value,attempt,graded_on,author_id)
                    SELECT e.id,'exam',5,1,CURRENT_DATE::text,t.id FROM e,t;
            """)
            before = stack.snapshot()
            stack.compose(
                "up", "-d", "--force-recreate", "--wait", "--wait-timeout", "180", capture=False
            )
            url = stack.url()
            wait_ready(url)
            assert stack.snapshot() == before
            passed("All table data persists after container recreation")
            stack.env["APP_IMAGE_TAG"] = project + "-v2"
            stack.compose("build", "--no-cache", capture=False)
            stack.compose("up", "-d", "--wait", "--wait-timeout", "180", capture=False)
            url = stack.url()
            wait_ready(url)
            assert stack.inspect("app1")["Config"]["Image"].endswith("-v2")
            assert stack.snapshot() == before
            passed("Clean image rebuild, new image tag rollout and data persistence")
            stack.compose("stop", "-t", "25", "app1", capture=False)
            stopped = stack.inspect("app1")
            assert stopped["State"]["ExitCode"] == 0 and not stopped["State"]["OOMKilled"]
            logs = stack.compose("logs", "--no-color", "app1").decode()
            assert "Application shutdown complete" in logs
            for _ in range(12):
                body, headers = request(url + "/api/health")
                assert body["database"] == "ok" and headers["X-Instance-ID"] == "app2"
            request(url + "/api/auth/me", cookie=cookie)
            passed("Graceful SIGTERM exit=0; surviving replica serves health and existing session")
            dump = stack.compose(
                "exec",
                "-T",
                "db",
                "pg_dump",
                "-U",
                "progress_owner",
                "-d",
                "progress",
                "-Fc",
                "--no-owner",
            )
            assert dump.startswith(b"PGDMP")
            stack.compose(
                "--profile",
                "recovery",
                "up",
                "-d",
                "--wait",
                "--wait-timeout",
                "180",
                "db-restore",
                capture=False,
            )
            assert next(
                m["Name"]
                for m in stack.inspect("db")["Mounts"]
                if m["Destination"] == "/var/lib/postgresql/data"
            ) != next(
                m["Name"]
                for m in stack.inspect("db-restore")["Mounts"]
                if m["Destination"] == "/var/lib/postgresql/data"
            )
            stack.compose(
                "exec",
                "-T",
                "db-restore",
                "pg_restore",
                "-U",
                "progress_owner",
                "-d",
                "progress",
                "--no-owner",
                "--no-privileges",
                "--single-transaction",
                "--exit-on-error",
                data=dump,
            )
            assert stack.snapshot("db-restore") == before
            stack.compose(
                "run", "--rm", "--no-deps", "-e", "PGHOST=db-restore", "migrate", capture=False
            )
            # Read restored data using the application's restricted database role.
            output = stack.compose(
                "run",
                "--rm",
                "--no-deps",
                "-e",
                "PGHOST=db-restore",
                "app1",
                "python",
                "-c",
                "import lab4.runtime, os, psycopg; "
                "db=psycopg.connect(os.environ['DATABASE_URL']); "
                "print(db.execute('SELECT name FROM groups').fetchall())",
            )
            assert marker.encode() in output
            assert stack.snapshot("db-restore") == before
            passed(
                "Custom backup restored into a new volume; all tables equal; "
                "migration and DML access work"
            )
            stack.compose("start", "app1", capture=False)
            deadline = time.monotonic() + 30
            recovered_nodes = set()
            while recovered_nodes != {"app1", "app2"}:
                recovered_nodes.add(request(url + "/api/health")[1]["X-Instance-ID"])
                if time.monotonic() >= deadline:
                    raise RuntimeError("Restarted replica did not rejoin within 30s")
                time.sleep(1)
            assert {request(url + "/api/health")[1]["X-Instance-ID"] for _ in range(12)} == {
                "app1",
                "app2",
            }
            passed("Recovered replica automatically rejoins upstream")
        except BaseException:
            # Logs contain application events, not settings or passwords.
            (REPORTS / "failure.log").write_bytes(stack.compose("logs", "--no-color"))
            raise
        finally:
            stack.compose(
                "--profile", "recovery", "down", "--volumes", "--remove-orphans", capture=False
            )
            run(
                [
                    "docker",
                    "image",
                    "rm",
                    f"progress-app:{project}-v1",
                    f"progress-app:{project}-v2",
                ]
            )
    if fingerprint() != checked_sources:
        raise RuntimeError("Sources/settings changed during container-check; repeat the gate")
    RECEIPT.write_text(
        json.dumps(
            {
                "fingerprint": checked_sources,
                "platform": platform.platform(),
                "passed": events,
                "elapsed_seconds": round(time.time() - started, 1),
            },
            indent=2,
        )
        + "\n"
    )
    print(f"Container gate PASSED: {RECEIPT.relative_to(ROOT)}", flush=True)


def operate(action, filename):
    check()
    if not ENV_FILE.exists():
        raise RuntimeError("Run make container-init first")
    stack = Stack("progresslab4", ENV_FILE)
    if action == "up":
        if not RECEIPT.exists() or json.loads(RECEIPT.read_text())["fingerprint"] != fingerprint():
            raise RuntimeError(
                "Run make container-check successfully for these exact sources/settings first"
            )
        stack.compose("build", capture=False)
        stack.compose("up", "-d", "--wait", "--wait-timeout", "180", capture=False)
    elif action == "down":
        stack.compose("--profile", "recovery", "down", capture=False)
    elif action == "backup":
        if not filename:
            raise RuntimeError("Specify FILE=lab4/backups/name.dump (must not exist)")
        path = Path(filename)
        path.parent.mkdir(parents=True, exist_ok=True)
        content = stack.compose(
            "exec",
            "-T",
            "db",
            "pg_dump",
            "-U",
            "progress_owner",
            "-d",
            "progress",
            "-Fc",
            "--no-owner",
        )
        with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as out:
            out.write(content)
        print(f"Backup created: {path}")
    elif action == "restore":
        if not filename:
            raise RuntimeError("Specify FILE=lab4/backups/name.dump")
        # Refuse to overwrite any existing recovery volume.
        existing = run(
            ["docker", "volume", "ls", "-q", "--filter", "name=^progresslab4_restoredata$"]
        )
        if existing.strip():
            raise RuntimeError(
                "Recovery volume exists; choose a new project or archive its data first"
            )
        content = Path(filename).read_bytes()
        if not content.startswith(b"PGDMP"):
            raise RuntimeError("Expected a PostgreSQL custom-format backup")
        stack.compose(
            "--profile",
            "recovery",
            "up",
            "-d",
            "--wait",
            "--wait-timeout",
            "180",
            "db-restore",
            capture=False,
        )
        stack.compose(
            "exec",
            "-T",
            "db-restore",
            "pg_restore",
            "-U",
            "progress_owner",
            "-d",
            "progress",
            "--no-owner",
            "--no-privileges",
            "--single-transaction",
            "--exit-on-error",
            data=content,
        )
        stack.compose(
            "run", "--rm", "--no-deps", "-e", "PGHOST=db-restore", "migrate", capture=False
        )
        print("Restored into progresslab4_restoredata; source database remains available")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["init", "check", "up", "down", "backup", "restore"])
    parser.add_argument("--file")
    args = parser.parse_args()
    os.chdir(ROOT)
    if args.action == "init":
        initialize(ENV_FILE)
    elif args.action == "check":
        gate()
    else:
        operate(args.action, args.file)


if __name__ == "__main__":
    main()
