"""Tests for the alert definitions and their setup script (slice SR1): shape, names, the filters, the staff address kept out of every output, offline dry runs."""
# ruff: noqa: S603, S607, UP031

import importlib.util
import json
import os
import re
import stat
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "scripts" / "alerts-setup.sh"
PROBE = "probe-address@example.com"


def _load():
    spec = importlib.util.spec_from_file_location("alerts", ROOT / "scripts" / "alerts.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


alerts = _load()
JOBS = ["backup", "remind-days", "notify-openings", "refresh-feeds"]


def _regex_of(policy):
    filt = policy["conditions"][0]["conditionThreshold"]["filter"]
    return re.search(r'full_match\("([^"]+)"\)', filt).group(1)


def test_every_policy_renders_with_its_display_name_and_one_condition():
    for name in alerts.POLICIES:
        policy = alerts.render(name)
        assert policy["displayName"] == "bv-alert-" + name
        assert len(policy["conditions"]) == 1
        assert policy["enabled"] is True
        assert policy["notificationChannels"] == [alerts.PLACEHOLDER_CHANNEL]


def test_channel_is_a_resource_name_passed_in_never_an_address():
    out = alerts.render("5xx", "projects/p/notificationChannels/7")
    assert out["notificationChannels"] == ["projects/p/notificationChannels/7"]
    for path in (ROOT / "scripts" / "monitoring").glob("*.json"):
        assert "@" not in path.read_text(), path.name
    assert "@" not in (ROOT / "scripts" / "alerts.py").read_text()


def test_each_policy_names_one_metric_so_it_costs_one_billed_reference():
    for name in alerts.POLICIES:
        filt = alerts.render(name)["conditions"][0]["conditionThreshold"]["filter"]
        assert filt.count("metric.type=") == 1, name


def test_job_filter_covers_four_jobs_of_both_countries_and_the_temporary_job():
    regex = _regex_of(alerts.render("jobs-failed"))
    for prefix in ("bv", "bv-il"):
        for job in JOBS:
            assert re.fullmatch(regex, "%s-%s" % (prefix, job)), job
    assert re.fullmatch(regex, "bv-alert-test")  # the done criterion tests the real policy
    for other in ("bv-migrate", "bv-staff-login", "bv-backup-extra", "xbv-backup"):
        assert not re.fullmatch(regex, other), other
    filt = alerts.render("jobs-failed")["conditions"][0]["conditionThreshold"]["filter"]
    assert 'metric.label.result="failed"' in filt
    assert (
        "run.googleapis.com/job/completed_execution_count" in filt
        and 'resource.type="cloud_run_job"' in filt
    )


def test_5xx_filter_covers_both_services_and_counts_over_five_minutes():
    cond = alerts.render("5xx")["conditions"][0]["conditionThreshold"]
    regex = _regex_of(alerts.render("5xx"))
    assert re.fullmatch(regex, "bv-web") and re.fullmatch(regex, "bv-web-il")
    assert not re.fullmatch(regex, "bv-web-other")
    assert 'metric.label.response_code_class="5xx"' in cond["filter"]
    assert (
        cond["aggregations"][0]["alignmentPeriod"] == "300s"
        and cond["aggregations"][0]["perSeriesAligner"] == "ALIGN_DELTA"
    )
    assert cond["comparison"] == "COMPARISON_GT" and cond["thresholdValue"] == 5


def test_uptime_policy_watches_every_check_by_id_so_a_temporary_check_is_caught():
    cond = alerts.render("uptime")["conditions"][0]["conditionThreshold"]
    assert "check_id=" not in cond["filter"]  # not pinned to the real checks' ids
    agg = cond["aggregations"][0]
    assert agg["crossSeriesReducer"] == "REDUCE_COUNT_FALSE"
    assert "metric.label.check_id" in agg["groupByFields"]
    assert cond["thresholdValue"] == 1 and cond["comparison"] == "COMPARISON_GT"


def test_names_come_from_the_country_matrix():
    assert alerts.service_names() == ["bv-web", "bv-web-il"]
    assert set(alerts.job_names()) == {"bv-%s" % j for j in JOBS} | {
        "bv-il-%s" % j for j in JOBS
    } | {alerts.TEST_JOB}


def test_a_placeholder_left_in_a_template_is_refused(tmp_path, monkeypatch):
    (tmp_path / "policy-uptime.json").write_text('{"displayName": "x", "a": "__NOPE__"}')
    monkeypatch.setattr(alerts, "DIR", tmp_path)
    with pytest.raises(ValueError):
        alerts.render("uptime")


def _fake_gcloud(tmp_path):
    """A gcloud that records any call: a dry run must never reach it."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    marker = tmp_path / "called"
    fake = bin_dir / "gcloud"
    fake.write_text('#!/bin/sh\necho "$@" >> "%s"\nexit 1\n' % marker)
    fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
    return bin_dir, marker


def _run(tmp_path, *args, email=PROBE):
    bin_dir, marker = _fake_gcloud(tmp_path)
    env = {"PATH": "%s:/usr/bin:/bin" % bin_dir, "HOME": str(tmp_path)}
    if email:
        env["STAFF_EMAIL"] = email
    done = subprocess.run(
        ["bash", str(SCRIPT), *args], capture_output=True, text=True, env=env, cwd=ROOT, timeout=60
    )
    return done, marker


@pytest.mark.parametrize("action", ["apply", "test-start", "test-stop", "remove"])
def test_dry_run_prints_commands_and_never_calls_gcloud(tmp_path, action):
    done, marker = _run(tmp_path, action)
    assert done.returncode == 0, done.stderr
    assert "DRY RUN" in done.stdout and "+ gcloud" in done.stdout
    assert not marker.exists(), "a dry run reached gcloud"


@pytest.mark.parametrize("action", ["apply", "test-start", "test-stop", "remove"])
def test_staff_address_is_in_no_output_even_when_set(tmp_path, action):
    done, _ = _run(tmp_path, action)
    assert PROBE not in done.stdout and PROBE not in done.stderr
    assert "probe-address" not in done.stdout + done.stderr


def test_dry_apply_lists_every_check_and_policy_and_the_channel(tmp_path):
    done, _ = _run(tmp_path, "apply", email=None)  # a dry run needs no address
    out = done.stdout
    assert done.returncode == 0, done.stderr
    for host in ("bettervolunteer.org", "il.bettervolunteer.org"):
        assert "bv-alert-health-%s" % host in out
    for name in alerts.POLICIES:
        assert "bv-alert-%s" % name in out
    assert "channels create" in out + done.stderr
    assert out.count("--path=/health") == 2 and "--validate-ssl=true" in out


def test_test_start_uses_the_404_page_and_a_failing_job(tmp_path):
    done, _ = _run(tmp_path, "test-start")
    assert "--path=/alert-test-404" in done.stdout and "bv-alert-test-404" in done.stdout
    assert "run jobs create bv-alert-test" in done.stdout and "--max-retries=0" in done.stdout
    assert "SystemExit(1)" in done.stdout and "run jobs execute bv-alert-test" in done.stdout


def test_unknown_action_is_refused(tmp_path):
    done, _ = _run(tmp_path, "everything")
    assert done.returncode == 1 and "Use one of" in done.stderr


def test_script_keeps_the_address_private():
    text = SCRIPT.read_text()
    assert "set -x" not in text and "xtrace" not in text
    assert (
        "--format='value(name)'" in text
    )  # the default output of channels create echoes the address
    assert "umask 077" in text and "rm -f" in text and "mktemp" in text
    assert (
        "--channel-labels" not in text
    )  # an address in an argument is visible in the process list
    for line in text.splitlines():
        if line.lstrip().startswith("#") or (
            "$STAFF_EMAIL" not in line and "${STAFF_EMAIL" not in line
        ):
            continue
        # the only uses: the checks of its shape, the message that asks for it, and the write into the private file
        assert "echo" not in line and ("printf" not in line or '> "$file"' in line), line


def test_script_is_executable_by_bash_syntax():
    assert subprocess.run(["bash", "-n", str(SCRIPT)], capture_output=True).returncode == 0
    assert os.access(ROOT / "scripts" / "alerts.py", os.R_OK)


def test_ops_lists_every_check_policy_price_and_step():
    ops = (ROOT / "docs" / "OPS.md").read_text()
    assert "## Monitoring and alerts (slice SR1" in ops
    for item in (
        "bv-alert-staff-email",
        "bv-alert-health-bettervolunteer.org",
        "bv-alert-health-il.bettervolunteer.org",
        "bv-alert-uptime",
        "bv-alert-5xx",
        "bv-alert-jobs-failed",
        "September 1, 2027",
        "US$0.35",
        "US$0.30",
        "alerts-setup.sh apply --apply",
        "test-start --apply",
        "test-stop --apply",
        "remove --apply",
        "alert-test-404",
    ):
        assert item in ops, item
    assert (
        json.loads((ROOT / "scripts" / "monitoring" / "policy-uptime.json").read_text())[
            "displayName"
        ]
        in ops
    )


def test_apply_with_a_recording_gcloud_wires_the_channel_and_leaks_nothing(tmp_path):
    """A real (--apply) run against a gcloud that only records: the channel name reaches all three policies, the address
    reaches only the private file (which is gone afterwards), and it is in no argument and no output."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    log, capture, policies, path_file = (
        tmp_path / n for n in ("log", "capture", "policies", "pathfile")
    )
    fake = bin_dir / "gcloud"
    fake.write_text(
        f"""#!/bin/sh
echo "$@" >> "{log}"
for a in "$@"; do
  case "$a" in
    --channel-content-from-file=*) cp "${{a#*=}}" "{capture}"; echo "${{a#*=}}" > "{path_file}" ;;
    --policy-from-file=*) cat "${{a#*=}}" >> "{policies}" ;;
  esac
done
case "$*" in *"channels create"*) echo projects/p/notificationChannels/9 ;; esac
exit 0
"""
    )
    fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
    env = {"PATH": f"{bin_dir}:/usr/bin:/bin", "HOME": str(tmp_path), "STAFF_EMAIL": PROBE}
    done = subprocess.run(
        ["bash", str(SCRIPT), "apply", "--apply"],
        capture_output=True,
        text=True,
        env=env,
        cwd=ROOT,
        timeout=60,
    )
    assert done.returncode == 0, done.stderr
    assert PROBE in capture.read_text()  # the channel really was made from the address
    assert not Path(path_file.read_text().strip()).exists()  # and the private file was removed
    for text in (done.stdout, done.stderr, log.read_text(), policies.read_text()):
        assert PROBE not in text
    assert policies.read_text().count("projects/p/notificationChannels/9") == 3
    calls = log.read_text()
    assert (
        calls.count("monitoring uptime create") == 2
        and calls.count("monitoring policies create") == 3
    )
    assert "--format=value(name)" in calls
