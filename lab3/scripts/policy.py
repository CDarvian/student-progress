"""Reject silent weakening of the verification policy."""

import ast
import configparser
from pathlib import Path


def check():
    errors = []
    for root in (Path("tests"), Path("lab3/tests")):
        for path in root.rglob("*.py"):
            source = path.read_text()
            for node in ast.walk(ast.parse(source)):
                if isinstance(node, ast.Attribute) and node.attr in {"skip", "skipif", "xfail"}:
                    errors.append(f"{path}: skip/xfail is forbidden")
            if "# nosec" in source or "# noqa" in source:
                errors.append(f"{path}: analyzer suppression requires a documented policy change")
    for path in Path("app").rglob("*.py"):
        if any(marker in path.read_text() for marker in ("# nosec", "# noqa", "pragma: no cover")):
            errors.append(f"{path}: undocumented analyzer/coverage exclusion")
    config = configparser.ConfigParser()
    config.read("lab3/coverage.ini")
    if config.getfloat("report", "fail_under") < 80:
        errors.append("Coverage threshold must be at least 80%")
    if config.has_option("run", "omit") or config.has_option("report", "exclude_lines"):
        errors.append("Coverage exclusions require a documented policy change")
    if errors:
        raise SystemExit("\n".join(errors))
    print("Verification policy: OK")


if __name__ == "__main__":
    check()
