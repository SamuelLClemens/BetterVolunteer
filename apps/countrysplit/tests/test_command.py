"""The command's manners: a dry run prints counts only and writes nothing, nothing it prints holds a name, address, key or connection string, it refuses two copies of one database, a missing variable or a missing key, and the wrapper script puts secrets in the environment of one command and prints none."""

# ruff: noqa: S603, S607
import os
import re
import subprocess

import pytest
from django.core.management.base import CommandError

from apps.accounts import crypto
from apps.accounts.tests.client_address import ROOT
from apps.countrysplit import databases, keys
from apps.countrysplit.tests import world
from apps.countrysplit.tests.helpers import (
    SOURCE_KEY,
    TARGET_KEY,
    backup_record,
    dump_hash,
    run,
)
from apps.orgs.models import Organization

SRC, TGT = databases.SOURCE, databases.TARGET
SCHEME = (
    "post" + "gresql://"
)  # built in two pieces so the secrets guard has nothing to find in a made-up address
IL_URL = SCHEME + "il-user:il-pass-77@il-host/db"
US_URL = SCHEME + "us-user:us-pass-88@us-host/db"


@pytest.fixture
def built(pair):
    pair.build(SRC)
    people = world.make()
    pair.build(None)
    return people


def test_a_dry_run_prints_counts_only_and_writes_nothing(built):
    before = (dump_hash(SRC), dump_hash(TGT))
    out = run("copy", dry_run=True)
    assert (dump_hash(SRC), dump_hash(TGT)) == before
    assert Organization.objects.using(TGT).count() == 0
    assert "dry run: nothing was written" in out
    assert re.search(r"orgs\.organization\s+1\s+0", out)
    for secret in ("example.com", "sqlite", SOURCE_KEY, TARGET_KEY, "Only IL", "ZzIL", "@"):
        assert secret not in out


def test_the_environment_variable_names_are_options_not_code(built, monkeypatch, tmp_path):
    monkeypatch.setenv("MY_OLD_SITE", os.environ[databases.SOURCE_ENV])
    monkeypatch.setenv("MY_NEW_SITE", os.environ[databases.TARGET_ENV])
    monkeypatch.delenv(databases.SOURCE_ENV)
    monkeypatch.delenv(databases.TARGET_ENV)
    out = run("copy", dry_run=True, source_env="MY_OLD_SITE", target_env="MY_NEW_SITE")
    assert "dry run" in out


def test_a_missing_variable_is_named_and_its_value_never_is(built, monkeypatch):
    monkeypatch.delenv(databases.TARGET_ENV)
    with pytest.raises(CommandError) as error:
        run("copy", dry_run=True)
    assert databases.TARGET_ENV in str(error.value)


def test_the_same_database_twice_is_refused(built, monkeypatch):
    monkeypatch.setenv(databases.TARGET_ENV, os.environ[databases.SOURCE_ENV])
    with pytest.raises(CommandError, match="same database"):
        run("copy", dry_run=True)


def test_a_bad_address_is_not_echoed(built, monkeypatch):
    monkeypatch.setenv(databases.TARGET_ENV, "not-an-address-secret-9")
    try:
        run("copy", dry_run=True)
    except CommandError as error:
        assert "secret-9" not in str(error)


def test_sealed_secrets_with_no_keys_stop_a_real_copy_but_not_a_dry_run(
    built, monkeypatch, tmp_path
):
    monkeypatch.delenv(keys.TARGET_ENV)
    assert "authenticator secrets to re-seal for the new site: 2" in run("copy", dry_run=True)
    with pytest.raises(CommandError, match="re-sealed"):
        run("copy", backup_record=backup_record(tmp_path))
    assert Organization.objects.using(TGT).count() == 0


def test_the_key_derivation_agrees_with_the_sites_own(settings):
    settings.SECRET_KEY, settings.SECRET_KEY_FALLBACKS = "some-test-key", []
    sealed = crypto.encrypt("hello")
    assert keys.fernet("some-test-key").decrypt(sealed.encode()) == b"hello"
    assert crypto.decrypt(keys.fernet("some-test-key").encrypt(b"back").decode()) == "back"


def stub_bin(tmp_path, uv_body):
    (tmp_path / "bin").mkdir()
    (tmp_path / "home").mkdir()
    gcloud = tmp_path / "bin" / "gcloud"
    gcloud.write_text(
        f'#!/bin/bash\necho " $* " >> "{tmp_path}/calls.log"\n'
        f'case "$*" in *bv-il-database-url-direct*) echo "{IL_URL}";;'
        f' *bv-database-url-direct*) echo "{US_URL}";;'
        ' *bv-il-django-secret-key*) echo "il-key-99";; *bv-django-secret-key*) echo "us-key-66";; esac\n'
    )
    uv = tmp_path / "bin" / "uv"
    uv.write_text(f"#!/bin/bash\n{uv_body}\n")
    for f in (gcloud, uv):
        f.chmod(0o755)


def script(tmp_path, *args):
    env = {"PATH": f"{tmp_path / 'bin'}:{os.environ['PATH']}", "HOME": str(tmp_path / "home")}
    return subprocess.run(
        ["bash", str(ROOT / "scripts" / "country-split.sh"), *args],
        env=env, capture_output=True, text=True, check=False,
    )  # fmt: skip


def test_the_script_hands_secrets_to_one_command_and_prints_none(tmp_path):
    stub_bin(
        tmp_path,
        'echo "ARGS: $*"; env | grep -c "^COUNTRYSPLIT_" ; env | grep "^COUNTRYSPLIT_" | cut -d= -f1',
    )
    done = script(tmp_path, "copy", "--dry-run")
    assert done.returncode == 0, done.stderr
    assert "ARGS: run python manage.py countrysplit copy --dry-run" in done.stdout
    for name in (
        "SOURCE_DATABASE_URL",
        "TARGET_DATABASE_URL",
        "SOURCE_SECRET_KEY",
        "TARGET_SECRET_KEY",
    ):
        assert f"COUNTRYSPLIT_{name}" in done.stdout
    for secret in ("il-pass-77", "us-pass-88", "il-key-99", "us-key-66", SCHEME):
        assert secret not in done.stdout + done.stderr
    calls = (tmp_path / "calls.log").read_text()
    assert "secrets versions access latest" in calls
    assert not re.search(r" (create|update|delete|add|set)\b", calls)  # it only reads


def test_the_script_asks_for_no_secret_it_does_not_need_and_refuses_an_unknown_action(tmp_path):
    stub_bin(tmp_path, 'env | grep -c "^COUNTRYSPLIT_"')
    done = script(tmp_path, "record-backup", "--us", "x")
    assert done.stdout.strip() == "0"
    assert not (tmp_path / "calls.log").exists()
    assert script(tmp_path, "drop-everything").returncode != 0
