"""The fast check tier (BV2-8): guards without the browser check, lint, and only the tests of the apps this branch changed, not marked slow."""
# Usage: uv run python scripts/fast.py        (the full tier is what CI runs: scripts/check.py, ruff, then `uv run pytest -n auto`)
# Tests build their database from the models (--no-migrations); the full tier and CI run the migrations. Target: under 60 seconds. A change outside apps/ (config, scripts, static) runs the core app's tests.

import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def lines(*cmd):
    out = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True).stdout
    return [line for line in out.splitlines() if line]


def changed_apps():
    names = lines("git", "diff", "--name-only", "origin/main...HEAD")
    names += lines("git", "diff", "--name-only", "HEAD")
    names += [row[3:] for row in lines("git", "status", "--porcelain")]
    apps = {n.split("/")[1] for n in names if n.startswith("apps/") and n.count("/") >= 2}
    return sorted(a for a in apps if (ROOT / "apps" / a / "tests").is_dir()) or ["core"]


def step(label, *cmd):
    start = time.monotonic()
    code = subprocess.run(cmd, cwd=ROOT).returncode
    print(
        "[fast] %-8s %s in %.1fs"
        % (label, "ok" if code == 0 else "FAILED", time.monotonic() - start)
    )
    return code


def main():
    begin = time.monotonic()
    tests = ["apps/%s/tests" % a for a in changed_apps()]
    run = ("uv", "run")
    failed = sum(
        bool(code)
        for code in (
            step("guards", *run, "python", "scripts/check.py", "--fast"),
            step("lint", *run, "ruff", "check", "."),
            step("format", *run, "ruff", "format", "--check", "."),
            step(
                "tests", *run, "pytest", "-n", "auto", "--no-migrations", "-m", "not slow", *tests
            ),
        )
    )
    print("[fast] total %.1fs, %d step(s) failed" % (time.monotonic() - begin, failed))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
