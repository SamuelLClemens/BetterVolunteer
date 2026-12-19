"""BV2-8: a broad except must log, the weekly workflow is weekly and bounded, the coverage floors exist, and one failing precached file cannot fail the worker's install."""

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))

import check_excepts  # noqa: E402


def run(source):
    return check_excepts.check_excepts(["apps/x/y.py"], lambda rel: source)


def test_a_broad_except_that_only_swallows_is_reported():
    assert run("try:\n    pass\nexcept Exception:\n    pass\n")
    assert run("try:\n    pass\nexcept:\n    pass\n")
    assert run("try:\n    pass\nexcept (ValueError, BaseException):\n    pass\n")


def test_a_broad_except_that_logs_or_raises_passes():
    assert not run("try:\n    pass\nexcept Exception as e:\n    logger.warning('x %s', e)\n")
    assert not run("try:\n    pass\nexcept Exception:\n    raise\n")
    assert not run("try:\n    pass\nexcept ValueError:\n    pass\n")


def test_the_whole_project_has_no_silent_broad_except():
    files = [p.relative_to(ROOT).as_posix() for p in ROOT.glob("apps/**/*.py")]
    files += [p.relative_to(ROOT).as_posix() for p in ROOT.glob("config/**/*.py")]
    errors = check_excepts.check_excepts(files, lambda rel: (ROOT / rel).read_text())
    assert errors == []


def test_the_weekly_workflow_is_weekly_bounded_and_replaces_itself():
    text = (ROOT / ".github/workflows/weekly-checks.yml").read_text()
    (cron,) = re.findall(r'cron:\s*"([^"]+)"', text)
    minute, hour, day_of_month, month, day_of_week = cron.split()
    assert day_of_month == "*" and month == "*" and day_of_week.isdigit()
    assert text.count("timeout-minutes:") == text.count("runs-on:") == 2
    assert "concurrency:" in text and "update_flow_check.py" in text and "check_coverage.py" in text


def test_the_coverage_floors_cover_hours_rewards_and_orgs():
    floors = json.loads((ROOT / "scripts/coverage_floor.json").read_text())
    assert set(floors) == {"hours", "rewards", "orgs"}
    assert all(0 < value <= 100 for value in floors.values())


def test_the_worker_adds_each_file_alone_and_only_the_offline_pages_may_fail_the_install():
    source = (ROOT / "apps/core/sw.js").read_text()
    assert "addAll" not in source and "cache.add(" in source
    assert "OFFLINE.test(url) ? added : added.catch" in source
