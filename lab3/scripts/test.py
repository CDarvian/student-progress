"""Mandatory test gate with isolated configuration and no skipped/xfail results."""

import os
from pathlib import Path

import pytest
from dotenv import load_dotenv


class StrictResults:
    def pytest_sessionfinish(self, session, exitstatus):
        reporter = session.config.pluginmanager.get_plugin("terminalreporter")
        if any(reporter.stats.get(key) for key in ("skipped", "xfailed", "xpassed")):
            session.exitstatus = 1


def main():
    load_dotenv("lab3/.env.test")
    if not os.environ.get("TEST_DATABASE_URL"):
        raise SystemExit("TEST_DATABASE_URL is required; configure lab3/.env.test")
    if os.environ.get("PYTEST_ADDOPTS"):
        raise SystemExit("PYTEST_ADDOPTS is forbidden in the mandatory gate")
    # Bootstrap commands exercised by tests must not read the working application .env.
    os.environ["APP_ENV_FILE"] = os.devnull
    os.environ["ADMIN_LOGIN"] = "admin"
    Path("lab3/reports").mkdir(exist_ok=True)
    return pytest.main(
        [
            "-c",
            "lab3/pytest.ini",
            "--cov=app",
            "--cov-config=lab3/coverage.ini",
            "--cov-report=term-missing",
            "--cov-report=xml:lab3/reports/coverage.xml",
            "--cov-report=html:lab3/reports/htmlcov",
            "--junitxml=lab3/reports/junit.xml",
        ],
        plugins=[StrictResults()],
    )


if __name__ == "__main__":
    raise SystemExit(main())
