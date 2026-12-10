"""Policy regression tests: unsafe changes must fail before Docker is used."""

import copy
import unittest

import yaml

from lab3.containers.policy import HERE, check, validate


class PolicyTests(unittest.TestCase):
    def setUp(self):
        self.config = yaml.safe_load((HERE / "compose.yaml").read_text())
        self.files = [
            (HERE / name).read_text()
            for name in ("Dockerfile", "Dockerfile.dockerignore", "requirements.lock", "nginx.conf")
        ]

    def test_valid_policy(self):
        check()

    def test_rejects_unsafe_configuration(self):
        mutations = [
            ("app1", "user", "0:0"),
            ("db", "ports", ["5432:5432"]),
            ("app1", "ports", ["8000:8000"]),
            ("nginx", "ports", ["0.0.0.0:8080:8080"]),
            ("db", "image", "postgres:latest"),
            ("db", "image", "postgres:16.16"),
            ("app2", "healthcheck", {"disable": True}),
            ("app2", "healthcheck", {"test": ["CMD", "true"]}),
            ("app1", "mem_limit", "0"),
            ("app1", "cpus", 0),
            ("app1", "privileged", True),
            ("app1", "network_mode", "host"),
            ("app1", "read_only", False),
            ("app1", "cap_add", ["SYS_ADMIN"]),
            ("app1", "volumes", ["/var/run/docker.sock:/var/run/docker.sock"]),
            ("app1", "depends_on", {}),
            ("app1", "command", ["sh"]),
            ("app1", "environment", {"ADMIN_PASSWORD": "embedded-password"}),
            ("app1", "build", {"context": ".", "args": {"TOKEN": "secret"}}),
        ]
        for service, key, value in mutations:
            with self.subTest(service=service, key=key):
                config = copy.deepcopy(self.config)
                config["services"][service][key] = value
                with self.assertRaises(ValueError):
                    validate(config, *self.files)

    def test_rejects_unsafe_build(self):
        for old, new in (
            ("USER 10001:10001", "USER root"),
            ("COPY app ./app", "COPY . ."),
            ("--require-hashes", "--no-deps"),
            ("STOPSIGNAL SIGTERM", "STOPSIGNAL SIGKILL"),
            ("FROM python:3.12.12-slim-bookworm@", "FROM python:latest@"),
        ):
            with self.subTest(change=new):
                files = self.files.copy()
                files[0] = files[0].replace(old, new)
                with self.assertRaises(ValueError):
                    validate(self.config, *files)

    def test_rejects_external_backend(self):
        self.config["networks"]["backend"]["internal"] = False
        with self.assertRaises(ValueError):
            validate(self.config, *self.files)


if __name__ == "__main__":
    unittest.main()
