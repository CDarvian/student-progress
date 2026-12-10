"""Fail closed on unsafe container settings, before contacting Docker."""

import re
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SERVICES = {"db", "migrate", "app1", "app2", "nginx", "db-restore"}
USERS = {"db": "999:999", "db-restore": "999:999", "nginx": "101:101"}
COMMON = {
    "logging",
    "image",
    "build",
    "user",
    "read_only",
    "tmpfs",
    "mem_limit",
    "cpus",
    "networks",
    "environment",
    "healthcheck",
    "depends_on",
    "cap_drop",
    "security_opt",
    "pids_limit",
    "restart",
    "stop_grace_period",
    "volumes",
    "ports",
    "command",
    "entrypoint",
    "profiles",
}
ENV_KEYS = {
    "PGHOST",
    "PGDATABASE",
    "PGUSER",
    "PGPASSWORD",
    "ADMIN_PASSWORD",
    "ADMIN_LOGIN",
    "COOKIE_SECURE",
    "INSTANCE_ID",
    "APP_DB_PASSWORD",
    "POSTGRES_USER",
    "POSTGRES_DB",
    "POSTGRES_PASSWORD",
    "POSTGRES_INITDB_ARGS",
}


def validate(config, dockerfile, ignore, lock, nginx):
    errors = []

    def require(ok, message):
        if not ok:
            errors.append(message)

    require(set(config.get("services", {})) == SERVICES, "Unexpected service inventory")
    require(
        config.get("networks") == {"frontend": {}, "backend": {"internal": True}},
        "Network isolation",
    )
    require(config.get("volumes") == {"pgdata": {}, "restoredata": {}}, "Named database volumes")
    for name, service in config.get("services", {}).items():
        require(not (set(service) - COMMON), f"{name}: unsupported settings")
        require(service.get("user") == USERS.get(name, "10001:10001"), f"{name}: non-root user")
        require(service.get("read_only") is True, f"{name}: read-only root filesystem")
        require(service.get("cap_drop") == ["ALL"], f"{name}: capabilities")
        require(service.get("security_opt") == ["no-new-privileges:true"], f"{name}: privileges")
        require(service.get("pids_limit") == 128, f"{name}: PID limit")
        require(
            service.get("logging")
            == {"driver": "json-file", "options": {"max-size": "10m", "max-file": "3"}},
            f"{name}: bounded logs",
        )
        require(service.get("stop_grace_period") == "25s", f"{name}: stop deadline")
        require(
            service.get("restart") == ("no" if name == "migrate" else "unless-stopped"),
            f"{name}: restart",
        )
        memory = str(service.get("mem_limit", ""))
        require(bool(re.fullmatch(r"(?:64|128|256|320|512)m", memory)), f"{name}: bounded memory")
        require(0 < float(service.get("cpus", 0)) <= 2, f"{name}: bounded CPU")
        require(
            not (set(service.get("environment", {})) - ENV_KEYS), f"{name}: environment allowlist"
        )
        for key, value in service.get("environment", {}).items():
            if "PASSWORD" in key:
                require(
                    str(value).startswith("${") and ":?" in value, f"{name}: runtime secret {key}"
                )
        require(
            service.get("networks")
            == (["frontend", "backend"] if name == "nginx" else ["backend"]),
            f"{name}: networks",
        )
        expected_volumes = {
            "db": ["pgdata:/var/lib/postgresql/data"],
            "db-restore": ["restoredata:/var/lib/postgresql/data"],
            "nginx": ["./nginx.conf:/etc/nginx/nginx.conf:ro"],
        }.get(name)
        require(service.get("volumes") == expected_volumes, f"{name}: volume allowlist")
        require(
            service.get("ports")
            == (["127.0.0.1:${HTTP_PORT:-8080}:8080"] if name == "nginx" else None),
            f"{name}: published ports",
        )
        image = service.get("image", "")
        if name in {"app1", "app2", "migrate"}:
            require(image == "progress-app:${APP_IMAGE_TAG:-lab4}", f"{name}: local version tag")
            require(
                service.get("build")
                == {"context": "../..", "dockerfile": "lab3/containers/Dockerfile"},
                f"{name}: build context",
            )
            require("entrypoint" not in service, f"{name}: entrypoint override")
            require(
                service.get("command")
                == (
                    ["python", "-m", "lab3.containers.runtime", "migrate"]
                    if name == "migrate"
                    else None
                ),
                f"{name}: command override",
            )
        else:
            require(
                bool(re.fullmatch(r"[^\s]+:[0-9][^\s@]*@sha256:[0-9a-f]{64}", image)),
                f"{name}: version and digest required",
            )
            require("build" not in service, f"{name}: unexpected build")
        health = service.get("healthcheck", {})
        test = str(health.get("test", ""))
        required = (
            "pg_isready"
            if name in {"db", "db-restore"}
            else ("psycopg.connect" if name == "migrate" else "/api/health")
        )
        require(
            not health.get("disable") and required in test and "NONE" not in test,
            f"{name}: active healthcheck",
        )
        require(
            health.get("timeout") == "3s" and 0 < health.get("retries", 0) <= 20,
            f"{name}: bounded healthcheck",
        )
        if name in {"app1", "app2"}:
            require(
                service.get("depends_on")
                == {
                    "db": {"condition": "service_healthy"},
                    "migrate": {"condition": "service_completed_successfully"},
                },
                f"{name}: startup order",
            )
            require(service["environment"].get("PGUSER") == "progress_app", f"{name}: DML role")
    instructions = [
        line.strip()
        for line in dockerfile.splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]
    users = [line for line in instructions if line.startswith("USER ")]
    require(users == ["USER 10001:10001"], "Dockerfile: exactly one unprivileged USER")
    bases = [line for line in instructions if line.startswith("FROM ")]
    require(len(bases) == 1, "Dockerfile: exactly one pinned base")
    require("latest" not in dockerfile.lower(), "Dockerfile: latest forbidden")
    require(
        bool(re.search(r"^FROM \S+:[0-9]\S*@sha256:[0-9a-f]{64}$", dockerfile, re.M)),
        "Dockerfile: pinned base",
    )
    require(
        "USER 10001:10001" in dockerfile and "STOPSIGNAL SIGTERM" in dockerfile,
        "Dockerfile: user and signal",
    )
    require(
        "--require-hashes" in dockerfile and "HEALTHCHECK --" in dockerfile,
        "Dockerfile: hashes and healthcheck",
    )
    require(
        not re.search(r"^(ARG|ADD)\b|^COPY\s+\.\s|HEALTHCHECK\s+NONE", dockerfile, re.M),
        "Dockerfile: broad copy/build arguments forbidden",
    )
    require(
        "**\n!app/" in ignore and not re.search(r"^!(?:\.env|\*|\.)$", ignore, re.M),
        "Build context allowlist",
    )
    require(
        ".env" not in dockerfile and "PASSWORD=" not in dockerfile, "Dockerfile: embedded secrets"
    )
    entries = re.findall(r"^([\w.-]+)==([^\s]+) \\", lock, re.M)
    require(
        len(entries) >= 20 and lock.count("--hash=sha256:") >= len(entries),
        "Dependency versions and hashes",
    )
    require(
        "server app1:8000 resolve max_fails=1 fail_timeout=5s;" in nginx
        and "server app2:8000 resolve max_fails=1 fail_timeout=5s;" in nginx,
        "Nginx: two dynamic upstreams",
    )
    require(
        "proxy_next_upstream_tries 2;" in nginx and "non_idempotent" not in nginx,
        "Nginx: bounded safe retries",
    )
    if errors:
        raise ValueError("\n".join(errors))


def check():
    validate(
        yaml.safe_load((HERE / "compose.yaml").read_text()),
        (HERE / "Dockerfile").read_text(),
        (HERE / "Dockerfile.dockerignore").read_text(),
        (HERE / "requirements.lock").read_text(),
        (HERE / "nginx.conf").read_text(),
    )
    if (HERE / ".dockerignore").read_bytes() != (HERE / "Dockerfile.dockerignore").read_bytes():
        raise ValueError("Docker ignore files differ")
    print("Container policy: OK", flush=True)


if __name__ == "__main__":
    check()
