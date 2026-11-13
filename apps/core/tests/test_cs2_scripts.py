"""The Israeli instance scripts (slice CS2) change nothing unless told to: the setup script's dry run lists every command and runs only read commands, and the verification script reads only, fails for a thing that does not exist (even when the error message names it) and passes only on a real match."""

# ruff: noqa: S603, S607
import os
import subprocess

import pytest

from apps.accounts.tests.client_address import ROOT

WRITES = (
    " create ",
    "add-iam-policy-binding",
    " update ",
    " deploy ",
    "versions add",
    " delete ",
    " execute ",
    "set-iam-policy",
)


def stub_gcloud(tmp_path, body):
    """A fake gcloud first on PATH that logs each call; `body` is the bash that answers it."""
    (tmp_path / "bin").mkdir()
    stub = tmp_path / "bin" / "gcloud"
    stub.write_text(f'#!/bin/bash\necho " $* " >> "{tmp_path}/calls.log"\n{body}\n')
    stub.chmod(0o755)
    return tmp_path / "calls.log"


def run(tmp_path, script, *args, **env):
    # HOME points at an empty folder so the script's own PATH addition (~/google-cloud-sdk/bin) cannot reach a real gcloud.
    home = tmp_path / "home"
    home.mkdir(exist_ok=True)
    full = {"PATH": f"{tmp_path / 'bin'}:{os.environ['PATH']}", "HOME": str(home), **env}
    return subprocess.run(
        ["bash", str(ROOT / "scripts" / script), *args],
        env=full,
        capture_output=True,
        text=True,
        cwd=ROOT,
    )


SIGNED_IN_NOTHING_EXISTS = 'case "$*" in "auth list"*) echo someone@example.com;; *) exit 1;; esac'


def test_the_setup_dry_run_lists_every_command_and_runs_no_write(tmp_path):
    calls = stub_gcloud(tmp_path, SIGNED_IN_NOTHING_EXISTS)
    done = run(tmp_path, "setup-il-instance.sh")
    assert done.returncode == 0, done.stderr
    out = done.stdout
    assert "DRY RUN (changes nothing)" in out and "This was a DRY RUN: nothing was created." in out
    for command in (
        "gcloud iam service-accounts create bv-il-runtime",
        "gcloud secrets create bv-il-django-secret-key",
        "gcloud secrets create bv-il-database-url ",
        "gcloud secrets create bv-il-database-url-direct",
        "--role=roles/secretmanager.viewer",
        "gcloud storage buckets create gs://bv-images-il-4817",
        "--public-access-prevention",
        "--soft-delete-duration=7d",
        "--role=roles/storage.objectUser",
        "gcloud storage buckets create gs://bettervolunteer-prod-4817-bv-il-backups",
        "gcloud run deploy bv-web-il",
        "gcloud beta run domain-mappings create --service=bv-web-il --domain=il.bettervolunteer.org",
    ):
        assert command in out, command
    assert "versions add bv-il-django-secret-key" in out  # said, never run
    log = calls.read_text()
    assert not any(write in log for write in WRITES), log  # only read calls reached gcloud
    assert "lifecycle" in out and "bv-images-il-4817" in out


def test_the_setup_script_never_prints_a_secret_and_never_sets_the_switch(tmp_path):
    stub_gcloud(tmp_path, SIGNED_IN_NOTHING_EXISTS)
    out = run(tmp_path, "setup-il-instance.sh").stdout
    assert "gh variable set" not in out and "IL_ENABLED" in out and "postgres" not in out.lower()
    assert "never shown or saved" in out


def test_the_setup_script_refuses_a_bad_mode(tmp_path):
    stub_gcloud(tmp_path, SIGNED_IN_NOTHING_EXISTS)
    assert run(tmp_path, "setup-il-instance.sh", APPLY="yes").returncode != 0


def test_the_verification_script_fails_every_check_when_nothing_exists_even_if_errors_name_it(
    tmp_path,
):
    # Like gcloud: an error on stderr that names the thing it could not find, exit 1.
    calls = stub_gcloud(
        tmp_path,
        'case "$*" in "auth list"*) echo someone@example.com;; *) echo "ERROR: NOT_FOUND: bv-il-django-secret-key bv-web-il bv-il-runtime" >&2; exit 1;; esac',
    )
    done = run(tmp_path, "verify-il-instance.sh")
    assert done.returncode == 1
    assert "ok    bv-il-django-secret-key exists" not in done.stdout
    assert "ok    bv-web-il exists" not in done.stdout
    assert done.stdout.count("FAIL") >= 30
    assert not any(write in calls.read_text() for write in WRITES)


def test_the_verification_script_passes_a_check_only_on_a_real_match(tmp_path):
    stub_gcloud(
        tmp_path,
        'case "$*" in "auth list"*) echo someone@example.com;; *"secrets describe bv-il-django-secret-key"*) echo bv-il-django-secret-key;; *) exit 1;; esac',
    )
    out = run(tmp_path, "verify-il-instance.sh").stdout
    assert "ok    bv-il-django-secret-key exists" in out
    assert "ok    bv-il-database-url exists" not in out


@pytest.mark.parametrize(
    "script",
    ["setup-il-instance.sh", "verify-il-instance.sh", "store-db-secret.sh", "store-resend-key.sh"],
)
def test_the_scripts_parse(script):
    assert (
        subprocess.run(
            ["bash", "-n", str(ROOT / "scripts" / script)], capture_output=True
        ).returncode
        == 0
    )
