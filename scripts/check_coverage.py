"""Coverage floor for the hours, rewards and orgs apps (BV2-8): runs their tests under coverage and fails when an app is below its floor in scripts/coverage_floor.json."""
# Usage: uv run python scripts/check_coverage.py [--print]   (--print shows the measured numbers and does not compare)
# Statement coverage, tests and migrations left out. The floors are the measured percent rounded down, never a target: raise one only after a measured rise.
# Runs in one process, about ten minutes; the weekly workflow (.github/workflows/weekly-checks.yml) runs it, the pull request run does not.

import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FLOORS = ROOT / "scripts" / "coverage_floor.json"
APPS = ("hours", "rewards", "orgs")


def measure():
    """{app: percent} from one coverage run over the tests of APPS."""
    with tempfile.TemporaryDirectory() as tmp:
        data, out = str(Path(tmp) / "data"), str(Path(tmp) / "cov.json")
        sources = ",".join("apps/" + a for a in APPS)
        tests = ["apps/%s/tests" % a for a in APPS]
        run = ["uv", "run", "coverage"]
        omit = "*/tests/*,*/migrations/*"
        subprocess.run(
            [*run, "run", f"--data-file={data}", f"--source={sources}", f"--omit={omit}"]
            + ["-m", "pytest", "-q", "-p", "no:cacheprovider", *tests],
            cwd=ROOT,
            check=True,
        )
        subprocess.run([*run, "json", f"--data-file={data}", "-o", out], cwd=ROOT, check=True)
        files = json.loads(Path(out).read_text())["files"]
    result = {}
    for app in APPS:
        rows = [f["summary"] for name, f in files.items() if name.startswith("apps/%s/" % app)]
        total = sum(r["num_statements"] for r in rows)
        covered = sum(r["covered_lines"] for r in rows)
        result[app] = 100.0 * covered / total if total else 0.0
    return result


def main():
    measured = measure()
    for app, percent in measured.items():
        print("coverage %-8s %.2f%%" % (app, percent))
    if "--print" in sys.argv:
        return 0
    floors = json.loads(FLOORS.read_text())
    low = [a for a in APPS if measured[a] < floors[a]]
    for app in low:
        print(
            "FAIL: %s coverage %.2f%% is below its floor %s%%" % (app, measured[app], floors[app])
        )
    return 1 if low else 0


if __name__ == "__main__":
    sys.exit(main())
