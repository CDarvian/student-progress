"""Targeted mutation smoke test in a disposable copy; originals remain untouched."""

import json
import os
import shutil

# isolated pytest process, no shell; QUALITY_POLICY.md
import subprocess  # nosec B404
import sys
import tempfile
from pathlib import Path

MUTATIONS = [
    ("app/services.py", 'previous["value"] != 2', 'previous["value"] == 2', "retake-after-pass"),
    (
        "app/services.py",
        'data["attempt"] != len(attempts) + 1',
        'data["attempt"] == len(attempts) + 1',
        "attempt-sequence",
    ),
    (
        "app/services.py",
        'data["graded_on"] > date.today().isoformat()',
        'data["graded_on"] >= date.today().isoformat()',
        "today-boundary",
    ),
    ("app/schemas.py", "ge=1, le=3, strict=True", "ge=1, le=4, strict=True", "fourth-attempt"),
]


def run():
    root = Path.cwd()
    results = []
    with tempfile.TemporaryDirectory(prefix="progress-mutation-") as directory:
        work = Path(directory)
        shutil.copytree(root / "app", work / "app", ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copy(root / "lab3/tests/test_unit.py", work / "test_unit.py")
        (work / "pytest.ini").write_text("[pytest]\npythonpath = .\n")
        env = os.environ.copy()
        for name in ("PYTEST_ADDOPTS", "PYTHONPATH", "COVERAGE_PROCESS_START"):
            env.pop(name, None)

        def test():
            # current Python with fixed pytest arguments
            return subprocess.run(  # nosec B603
                [sys.executable, "-m", "pytest", "-q", "-c", "pytest.ini", "test_unit.py"],
                cwd=work,
                env=env,
                capture_output=True,
                text=True,
            )

        baseline = test()
        if baseline.returncode:
            raise SystemExit("Mutation baseline failed:\n" + baseline.stdout + baseline.stderr)
        for filename, old, new, name in MUTATIONS:
            original = (root / filename).read_text()
            if original.count(old) != 1:
                raise SystemExit(f"Mutation anchor must occur exactly once: {name}")
            (work / filename).write_text(original.replace(old, new))
            shutil.rmtree(work / "app/__pycache__", ignore_errors=True)
            result = test()
            (work / filename).write_text(original)
            shutil.rmtree(work / "app/__pycache__", ignore_errors=True)
            # Exit 1 means assertion failures; collection/runtime errors do not count as kills.
            killed = result.returncode == 1 and " failed" in result.stdout
            results.append({"mutation": name, "killed": killed})
            print(f"{name}: {'KILLED' if killed else 'SURVIVED/ERROR'}")
    reports = root / "lab3/reports"
    reports.mkdir(exist_ok=True)
    (reports / "mutations.json").write_text(json.dumps(results, indent=2) + "\n")
    if not all(item["killed"] for item in results):
        raise SystemExit(1)


if __name__ == "__main__":
    run()
