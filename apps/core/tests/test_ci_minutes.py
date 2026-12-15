"""The workflow rules that save Actions minutes (docs/OPS.md, Actions minutes): a merge starts no deploy, the daily deploy keeps clear of the other schedules, a replaced pull request run is cancelled, the image check covers what the image is built from, and the docs name the real hour and option."""

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
WORKFLOWS = ROOT / ".github" / "workflows"
OPS = (ROOT / "docs" / "OPS.md").read_text(encoding="utf-8")


def workflow(name):
    """The workflow file without its comment lines, so a comment never decides a test."""
    lines = (WORKFLOWS / name).read_text(encoding="utf-8").splitlines()
    return "\n".join(line for line in lines if not line.lstrip().startswith("#"))


def triggers(name):
    """The `on:` block of a workflow: the lines from `on:` to the next top-level key."""
    match = re.search(r"^on:\n((?:[ \t].*\n|\n)+)", workflow(name) + "\n", re.M)
    assert match, name
    return match.group(1)


def trigger_names(name):
    return re.findall(r"^  ([a-z_]+):", triggers(name), re.M)


def crons(name):
    return re.findall(r'cron:\s*"([^"]+)"', triggers(name))


def minute_of_day(cron):
    minute, hour = cron.split()[:2]
    return int(hour) * 60 + int(minute)


def test_a_merge_to_main_starts_no_deploy():
    assert trigger_names("deploy.yml") == ["schedule", "workflow_dispatch"]


def test_no_other_workflow_chains_into_a_deploy():
    for name in ("guards.yml", "image.yml", "backup.yml", "daily-jobs.yml"):
        assert "workflow_run" not in triggers(name), name
        assert "gh workflow run deploy" not in workflow(name), name


def test_the_daily_deploy_runs_once_a_day_at_a_minute_off_the_hour():
    (cron,) = crons("deploy.yml")
    minute, hour, *rest = cron.split()
    assert rest == ["*", "*", "*"] and minute.isdigit() and hour.isdigit()
    assert 0 < int(minute) < 60 and 0 <= int(hour) < 24  # the top of an hour is the busiest time


def test_the_daily_deploy_keeps_ninety_minutes_clear_of_the_backup_and_the_daily_jobs():
    (deploy,) = crons("deploy.yml")
    for other in (*crons("backup.yml"), *crons("daily-jobs.yml")):
        gap = abs(minute_of_day(deploy) - minute_of_day(other))
        assert min(gap, 24 * 60 - gap) >= 90, (deploy, other)


def test_the_ops_page_names_the_hour_of_the_daily_deploy_and_the_manual_option():
    (cron,) = crons("deploy.yml")
    minute, hour = cron.split()[:2]
    assert f"{int(hour):02d}:{int(minute):02d} UTC" in OPS
    assert "only_if_changed" in workflow("deploy.yml") and "only_if_changed" in OPS


def test_the_plan_decides_before_anything_is_built_and_every_later_job_waits_for_it():
    text = workflow("deploy.yml")
    assert "python3 scripts/deploy_plan.py" in text
    build = text.split("\n  build:\n", 1)[1].split("\n  deploy:\n", 1)[0]
    assert "needs: plan" in build and "if: needs.plan.outputs.deploy == 'true'" in build
    assert "needs: [plan, build]" in text.split("\n  deploy:\n", 1)[1]


def test_only_the_daily_run_and_a_manual_run_that_asks_for_it_look_at_what_is_serving():
    plan = workflow("deploy.yml").split("\n  plan:\n", 1)[1].split("\n  build:\n", 1)[0]
    assert "CHECK_CHANGED: ${{ github.event_name == 'schedule' || inputs.only_if_changed }}" in plan
    assert plan.count("if: env.CHECK_CHANGED == 'true'") == 2  # sign in, set up the cloud tool
    assert "actions: read" in plan and "id-token: write" in plan and "fetch-depth: 0" in plan


def test_a_newer_commit_replaces_the_older_pull_request_run_and_a_push_to_main_is_never_cancelled():
    text = workflow("guards.yml")
    assert "cancel-in-progress: ${{ github.event_name == 'pull_request' }}" in text
    assert (
        "format('guards-run-{0}', github.run_id)" in text
    )  # a push to main has a group of its own


def test_the_suite_runs_once_on_a_pull_request_and_a_docs_only_change_skips_it():
    text = workflow("guards.yml")
    sqlite = text.split("name: Tests (SQLite)", 1)[1].split("- name:", 1)[0]
    postgres = text.split("name: Tests (PostgreSQL)", 1)[1].split("- name:", 1)[0]
    assert "github.event_name == 'push'" in sqlite and "docs_only != 'true'" in sqlite
    assert "github.event_name" not in postgres and "docs_only != 'true'" in postgres
    assert "docs_only == 'true'" in text  # the tests that read the docs run instead


def test_both_suites_spread_over_the_runner_cpus_inside_the_one_job():
    text = workflow("guards.yml")
    for name in ("Tests (SQLite)", "Tests (PostgreSQL)"):
        step = text.split(f"name: {name}", 1)[1].split("- name:", 1)[0]
        assert "run: uv run pytest -n auto" in step, name  # xdist: more CPUs, not more jobs
    jobs = text.split("\njobs:\n", 1)[1]
    # A job bills in whole minutes, so the suite is one job. The only other job is `reuse` (BV-CI3): it runs on a push to main only, holds no tests,
    # and is skipped (not billed) on a pull request.
    assert re.findall(r"^  (\w[\w-]*):$", jobs, re.M) == ["reuse", "guards"]
    reuse = jobs.split("\n  guards:\n", 1)[0]
    assert "if: ${{ github.event_name == 'push' }}" in reuse and "pytest" not in reuse
    assert "pytest-xdist" in (ROOT / "pyproject.toml").read_text(encoding="utf-8")


def test_the_image_check_runs_only_on_a_pull_request_that_changes_what_the_image_is_made_of():
    assert trigger_names("image.yml") == ["pull_request"]
    block = triggers("image.yml")
    for path in (
        "Dockerfile",
        ".dockerignore",
        "pyproject.toml",
        "uv.lock",
        "config/**",
        "scripts/smoke.py",
        "static/**",  # collectstatic with hashed names fails on a CSS url() to a missing file
        "apps/**/static/**",
        "apps/**/locale/**",  # the image compiles the catalogues
        "scripts/i18n.py",
        ".github/workflows/image.yml",
    ):
        assert f'- "{path}"' in block, path


@pytest.mark.parametrize(("name", "minutes"), [("guards.yml", 25), ("image.yml", 15)])
def test_a_check_that_hangs_is_stopped(name, minutes):
    assert f"timeout-minutes: {minutes}" in workflow(name)
