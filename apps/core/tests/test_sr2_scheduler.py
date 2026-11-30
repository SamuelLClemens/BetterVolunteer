"""Tests for the Cloud Scheduler definitions, the drill setup and the serving-image reader (slice SR2): names, schedules, offline dry runs, a recording gcloud, the workflows' switch and the price in docs/OPS.md."""
# ruff: noqa: S603, S607

import importlib.util
import json
import re
import stat
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
SCHED_SH = ROOT / "scripts" / "scheduler-setup.sh"
DRILL_SH = ROOT / "scripts" / "drill-setup.sh"
SERVING = ROOT / "scripts" / "serving_image.py"
WORKFLOWS = ROOT / ".github" / "workflows"
IMAGE = "europe-west1-docker.pkg.dev/example-project/bv/bv-web:abc1234"


def _load(name):
    sys.path.insert(0, str(ROOT / "scripts"))
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


scheduler = _load("scheduler")


def test_five_jobs_for_the_united_states_and_ten_with_israel():
    us = scheduler.jobs()
    both = scheduler.jobs(il=True)
    assert [j["kind"] for j in us] == ["backup", "remind", "notify", "feeds", "drill"]
    assert len(both) == 10
    assert len({j["name"] for j in both}) == 10
    assert all(
        len(j["name"]) <= 63 and j["name"].startswith(("bv-sched-", "bv-il-sched-")) for j in both
    )


def test_the_backup_runs_every_six_hours_and_the_drill_after_a_backup_not_at_one():
    by_kind = {j["kind"]: j for j in scheduler.jobs()}
    assert by_kind["backup"]["cron"] == "17 */6 * * *"
    assert by_kind["backup"]["args"] == ["manage.py", "backup_data", "--label", "scheduled"]
    minute, hour = by_kind["drill"]["cron"].split()[:2]
    assert (minute, hour) != ("17", "*") and int(hour) not in (0, 6, 12, 18)
    for kind in ("remind", "notify", "feeds"):
        assert by_kind[kind]["args"] is None


def test_each_scheduler_job_starts_the_cloud_run_job_of_its_own_country():
    names = {j["name"]: j["cloud_run_job"] for j in scheduler.jobs(il=True)}
    assert names["bv-sched-backup"] == "bv-backup"
    assert names["bv-il-sched-backup"] == "bv-il-backup"
    assert names["bv-sched-drill"] == "bv-restore-drill"
    assert names["bv-il-sched-feeds"] == "bv-il-refresh-feeds"


def test_the_request_is_the_cloud_run_admin_api_run_call_with_the_override_as_its_body():
    job = scheduler.jobs()[0]
    assert scheduler.uri(job, "p", "europe-west1") == (
        "https://run.googleapis.com/v2/projects/p/locations/europe-west1/jobs/bv-backup:run"
    )
    body = json.loads(scheduler.body(job))
    assert body == {"overrides": {"containerOverrides": [{"args": job["args"]}]}}
    assert json.loads(scheduler.body(scheduler.jobs()[1])) == {}


def test_the_check_command_passes_and_the_definitions_hold_no_address():
    done = subprocess.run(
        [sys.executable, "-I", str(ROOT / "scripts" / "scheduler.py"), "check"],
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert done.returncode == 0 and "10 jobs" in done.stdout, done.stdout + done.stderr
    assert "@" not in (ROOT / "scripts" / "scheduler" / "schedule.json").read_text()


def _fake(tmp_path, script):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    fake = bin_dir / "gcloud"
    fake.write_text(script)
    fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
    return bin_dir


def _recording(tmp_path, extra=""):
    log = tmp_path / "log"
    bin_dir = _fake(tmp_path, f'#!/bin/sh\necho "$@" >> "{log}"\n{extra}\nexit 0\n')
    return bin_dir, log


def _bash(script, tmp_path, bin_dir, *args, env=None):
    full = {"PATH": f"{bin_dir}:/usr/bin:/bin", "HOME": str(tmp_path), **(env or {})}
    return subprocess.run(
        ["bash", str(script), *args],
        capture_output=True,
        text=True,
        env=full,
        cwd=ROOT,
        timeout=120,
    )


@pytest.mark.parametrize("action", ["apply", "pause", "resume", "remove", "list"])
def test_scheduler_dry_run_never_calls_gcloud(tmp_path, action):
    bin_dir, log = _recording(tmp_path)
    done = _bash(SCHED_SH, tmp_path, bin_dir, action)
    assert done.returncode == 0, done.stderr
    assert not log.exists()
    if action != "list":
        assert "DRY RUN" in done.stdout


def test_scheduler_apply_dry_run_lists_every_job_binding_and_the_account(tmp_path):
    bin_dir, _ = _recording(tmp_path)
    out = _bash(SCHED_SH, tmp_path, bin_dir, "apply", env={"WITH_IL": "1"}).stdout
    assert out.count("scheduler jobs create http") + out.count("scheduler jobs update http") == 10
    assert out.count("roles/run.jobsExecutorWithOverrides") == 10
    assert "cloudscheduler.googleapis.com" in out and "bv-scheduler@" in out
    assert "bv-il-sched-drill" in out and "jobs/bv-il-restore-drill:run" in out


def test_scheduler_refuses_an_unknown_action(tmp_path):
    bin_dir, log = _recording(tmp_path)
    done = _bash(SCHED_SH, tmp_path, bin_dir, "explode")
    assert done.returncode != 0 and not log.exists()


def test_scheduler_apply_creates_five_jobs_and_updates_them_when_they_exist(tmp_path):
    bin_dir, log = _recording(tmp_path, 'case "$*" in *"scheduler jobs describe"*) exit 1;; esac')
    done = _bash(SCHED_SH, tmp_path, bin_dir, "apply", "--apply")
    assert done.returncode == 0, done.stderr
    calls = log.read_text()
    assert calls.count("scheduler jobs create http") == 5 and "scheduler jobs update" not in calls
    assert calls.count("--oauth-service-account-email bv-scheduler@") == 5
    assert calls.count("--max-retry-attempts 1") == 5
    again_dir = tmp_path / "again"
    again_dir.mkdir()
    bin_dir, log = _recording(again_dir)
    again = _bash(SCHED_SH, again_dir, bin_dir, "apply", "--apply")
    assert again.returncode == 0
    assert log.read_text().count("scheduler jobs update http") == 5


def test_scheduler_pause_and_remove_touch_only_the_scheduler_jobs(tmp_path):
    for action, verb in (("pause", "pause"), ("remove", "delete")):
        sub = tmp_path / action
        sub.mkdir()
        bin_dir, log = _recording(sub)
        assert _bash(SCHED_SH, sub, bin_dir, action, "--apply").returncode == 0
        lines = log.read_text().splitlines()
        assert len(lines) == 5 and all(f"scheduler jobs {verb} bv-sched-" in line for line in lines)


@pytest.mark.parametrize("prefix", ["bv", "bv-il"])
def test_drill_setup_dry_run_calls_nothing_and_mounts_only_the_drill_database(tmp_path, prefix):
    bin_dir, log = _recording(tmp_path)
    done = _bash(DRILL_SH, tmp_path, bin_dir, env={"SECRET_PREFIX": prefix})
    assert done.returncode == 0, done.stderr
    assert not log.exists() and "DRY RUN" in done.stdout
    out = done.stdout
    assert f"DATABASE_URL={prefix}-drill-database-url:latest" in out.replace("\\,", ",")
    assert f"{prefix}-database-url" not in out.replace(f"{prefix}-drill-database-url", "")
    assert "roles/storage.objectViewer" in out and f"{prefix}-restore-drill" in out
    assert ("BV_COUNTRY=IL" in out) == (prefix == "bv-il")


def test_drill_setup_refuses_an_unknown_prefix_and_option(tmp_path):
    bin_dir, log = _recording(tmp_path)
    assert _bash(DRILL_SH, tmp_path, bin_dir, env={"SECRET_PREFIX": "other"}).returncode != 0
    assert _bash(DRILL_SH, tmp_path, bin_dir, "--go").returncode != 0
    assert not log.exists()


def test_drill_setup_waits_for_the_address_before_it_deploys_the_job(tmp_path):
    bin_dir, log = _recording(tmp_path, 'case "$*" in *"versions list"*) ;; esac')
    done = _bash(DRILL_SH, tmp_path, bin_dir, "--apply")
    assert done.returncode == 0, done.stderr
    assert "store-db-secret.sh drill" in done.stdout
    assert "run jobs deploy" not in log.read_text()


SERVICE = {
    "status": {
        "traffic": [
            {"revisionName": "bv-web-00007-abc", "percent": 100},
            {"revisionName": "bv-web-00008-new", "percent": 0, "tag": "candidate"},
        ]
    }
}
REVISIONS = {"bv-web-00007-abc": IMAGE, "bv-web-00008-new": IMAGE.replace("abc1234", "untested")}


def _serving_fake(tmp_path, service=SERVICE, revisions=REVISIONS):
    (tmp_path / "service.json").write_text(json.dumps(service))
    for name, image in revisions.items():
        (tmp_path / f"{name}.json").write_text(
            json.dumps({"spec": {"containers": [{"image": image}]}})
        )
    return _fake(
        tmp_path,
        f"""#!/bin/sh
case "$*" in
  *"services describe"*) cat "{tmp_path}/service.json" ;;
  *"revisions describe"*) cat "{tmp_path}/$4.json" ;;
  *) exit 1 ;;
esac
""",
    )


def _serving(tmp_path, **kw):
    bin_dir = _serving_fake(tmp_path, **kw)
    return subprocess.run(
        [sys.executable, "-I", str(SERVING), "bv-web", "europe-west1"],
        capture_output=True,
        text=True,
        env={"PATH": f"{bin_dir}:/usr/bin:/bin", "HOME": str(tmp_path)},
        timeout=60,
    )


def test_the_serving_image_is_the_one_with_the_traffic_not_the_newest_revision(tmp_path):
    done = _serving(tmp_path)
    assert done.returncode == 0, done.stderr
    assert done.stdout.strip() == IMAGE


def test_a_split_or_a_foreign_image_is_refused_with_nothing_on_stdout(tmp_path):
    split = {
        "status": {
            "traffic": [{"revisionName": "a", "percent": 50}, {"revisionName": "b", "percent": 50}]
        }
    }
    done = _serving(tmp_path, service=split, revisions={"a": IMAGE, "b": IMAGE})
    assert done.returncode == 1 and done.stdout == "" and "split" in done.stderr
    sub = tmp_path / "foreign"
    sub.mkdir()
    done = _serving(
        sub, revisions={"bv-web-00007-abc": "us-docker.pkg.dev/cloudrun/container/hello"}
    )
    assert done.returncode == 1 and done.stdout == ""


def test_the_serving_reader_needs_a_service_and_a_region(tmp_path):
    done = subprocess.run(
        [sys.executable, "-I", str(SERVING)], capture_output=True, text=True, timeout=60
    )
    assert done.returncode == 2


@pytest.mark.parametrize("name", ["backup.yml", "daily-jobs.yml"])
def test_the_github_crons_step_aside_once_the_scheduler_is_on_and_a_run_by_hand_still_works(name):
    text = (WORKFLOWS / name).read_text()
    assert "!(github.event_name == 'schedule' && vars.SCHEDULER_ENABLED == '1')" in text
    assert "workflow_dispatch:" in text
    assert "vars.DEPLOY_ENABLED == 'true'" in text


@pytest.mark.parametrize("name", ["backup.yml", "daily-jobs.yml"])
def test_the_fallback_jobs_are_pointed_at_the_serving_image_not_the_template(name):
    text = (WORKFLOWS / name).read_text()
    code = "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("#"))
    assert 'python3 -I scripts/serving_image.py "$SERVICE" "$REGION"' in code
    assert "spec.template.spec.containers" not in code
    assert text.index("actions/checkout") < text.index("serving_image.py")


def test_ops_records_the_price_every_job_and_every_owner_step():
    ops = (ROOT / "docs" / "OPS.md").read_text()
    for job in scheduler.jobs(il=True):
        assert f"`{job['name']}`" in ops, job["name"]
    for needle in (
        "US$0.10",
        "US$0.20",
        "US$0.70",
        "scripts/scheduler-setup.sh",
        "scripts/drill-setup.sh",
        "store-db-secret.sh drill",
        "SCHEDULER_ENABLED",
        "bv_drill",
        "restore_drill",
    ):
        assert needle in ops, needle
    assert not re.search(r"empty Neon database or branch", ops)


def test_ops_records_the_private_test_website_price_as_an_open_owner_decision():
    """SB1b: the price is written down before anything is created, and the decision stays the owner's."""
    ops = (ROOT / "docs" / "OPS.md").read_text()
    section = ops.split("## Private test website: its price", 1)[1].split("\n## ", 1)[0]
    for part in ("Cloud Run", "Neon", "Secret Manager", "Artifact Registry", "Image bucket"):
        assert part in section
    assert "Owner decision (not yet taken)" in section
    assert "nothing is built or created" in ops
