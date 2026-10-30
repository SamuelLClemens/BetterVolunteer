"""Backups: the dump holds what people entered, the restore drill proves it loads, and nothing is delivered unless it does."""

import gzip
import hashlib
import json

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import Client

from apps.core import backup

pytestmark = pytest.mark.django_db


@pytest.fixture
def people():
    users = [get_user_model().objects.create_user(f"person{n}@example.com") for n in range(3)]
    Client().force_login(users[0])  # leaves a session row, which a dump must not carry
    return users


@pytest.fixture
def dump(people, tmp_path):
    return backup.write_dump(tmp_path, "daily")


def test_a_dump_holds_what_people_entered_and_leaves_out_sessions(dump):
    path, manifest = dump
    rows = backup.row_counts(path)
    assert rows["accounts.user"] == 3
    assert not any(
        label.startswith(("sessions.", "contenttypes.", "auth.permission")) for label in rows
    )
    info = json.loads(manifest.read_text())
    assert info["rows"] == rows and info["file"] == path.name and info["label"] == "daily"
    assert info["sha256"] == hashlib.sha256(path.read_bytes()).hexdigest()


def test_the_imported_registers_are_not_in_the_dump_but_the_claims_are_kept(dump):
    from datetime import date

    from apps.orgs.models import RegistryEntry

    RegistryEntry.objects.create(
        country="US", identifier="1", kind=1, loaded_at=date.today(), name="Example"
    )
    path, _ = backup.write_dump(dump[0].parent, "again")
    rows = backup.row_counts(path)
    assert "orgs.registryentry" not in rows
    assert "orgs.registryentry" not in {m._meta.label_lower for m in backup.dumped_models()}
    assert "orgs.organization" in {m._meta.label_lower for m in backup.dumped_models()}


@pytest.mark.django_db(transaction=True)
def test_a_dump_before_migrating_skips_tables_the_release_adds(people, tmp_path):
    """The deploy backs up with the new image against the old schema: G3's first run died on `relation "rewards_pledge" does not exist`."""
    from django.db import connection

    from apps.rewards.models import Pledge, Redemption

    with connection.schema_editor() as editor:
        editor.delete_model(Redemption)
        editor.delete_model(Pledge)
    try:
        assert {"rewards.pledge", "rewards.redemption"} <= set(backup.missing_tables())
        path, manifest = backup.write_dump(tmp_path, "pre-migrate")
        rows = backup.row_counts(path)
        assert rows["accounts.user"] == 3 and not any(
            label.startswith("rewards.") for label in rows
        )
        assert (
            backup.restore_check(path) == {}
        )  # the drill migrates a scratch database, new tables included
    finally:
        with connection.schema_editor() as editor:
            editor.create_model(Pledge)
            editor.create_model(Redemption)
    assert backup.missing_tables() == []


def test_the_restore_drill_passes_for_a_good_dump(dump):
    assert backup.restore_check(dump[0]) == {}


def test_the_comparison_reports_rows_that_did_not_come_back():
    assert backup.compare({"a.x": 3, "a.y": 1}, {"a.x": 3, "a.y": 0, "a.z": 2}) == {
        "a.y": (1, 0),
        "a.z": (0, 2),
    }
    assert backup.compare({"a.x": 3}, {"a.x": 3, "a.y": 0}) == {}


def test_the_restore_drill_fails_loudly_on_a_damaged_file(dump):
    path = dump[0]
    path.write_bytes(path.read_bytes()[:40])
    with pytest.raises(
        (EOFError, OSError)
    ):  # row counts are read first, so a cut-off file fails there
        backup.restore_check(path)


def test_a_file_that_counts_fine_but_will_not_load_is_a_failed_restore(tmp_path):
    bad = tmp_path / "bad.json.gz"
    rows = [{"model": "accounts.user", "pk": 1, "fields": {"no_such_field": 1}}]
    bad.write_bytes(gzip.compress(json.dumps(rows).encode()))
    with pytest.raises(backup.RestoreFailed):
        backup.restore_check(bad)


def test_the_drill_never_uses_the_real_database(dump, monkeypatch):
    seen = {}
    real = backup.subprocess.run
    monkeypatch.setattr(
        backup.subprocess, "run", lambda *a, **kw: seen.update(kw["env"]) or real(*a, **kw)
    )
    monkeypatch.setenv("DATABASE_URL", "postgres://db.example.com/real")
    assert backup.restore_check(dump[0]) == {}
    assert seen["DATABASE_URL"].startswith("sqlite:///")


def test_the_command_delivers_to_a_folder_and_proves_the_restore(people, tmp_path, capsys):
    call_command("backup_data", "--to", str(tmp_path / "out"), "--label", "pre-migrate")
    names = sorted(p.name for p in (tmp_path / "out").iterdir())
    assert names[0].startswith("bv-pre-migrate-") and names[0].endswith(".json.gz")
    assert names[1].endswith(".manifest.json")
    assert "restore proven" in capsys.readouterr().out


class FakeBucket:
    def __init__(self):
        self.keys = {}

    def blob(self, key):
        bucket = self

        class Blob:
            def upload_from_filename(self, path):
                bucket.keys[key] = path

        return Blob()


def test_the_command_uploads_under_the_label(people, monkeypatch):
    fake = FakeBucket()
    monkeypatch.setattr(
        backup, "storage_bucket", lambda name: fake if name == "bv-backups" else None
    )
    call_command(
        "backup_data", "--to", "gs://bv-backups/", "--label", "daily", "--skip-restore-check"
    )
    assert len(fake.keys) == 2
    assert all(key.startswith("daily/bv-daily-") for key in fake.keys)


def test_the_bucket_comes_from_the_environment(people, monkeypatch):
    monkeypatch.setenv("BV_BACKUP_BUCKET", "bv-backups")
    fake = FakeBucket()
    monkeypatch.setattr(backup, "storage_bucket", lambda name: fake)
    call_command("backup_data", "--skip-restore-check")
    assert len(fake.keys) == 2


def test_nothing_is_delivered_when_the_drill_fails(people, tmp_path, monkeypatch):
    monkeypatch.setattr(backup, "restore_check", lambda dump: {"accounts.user": (3, 0)})
    with pytest.raises(CommandError, match="nothing delivered"):
        call_command("backup_data", "--to", str(tmp_path / "out"))
    assert not (tmp_path / "out").exists()


def test_the_command_needs_a_destination(monkeypatch):
    monkeypatch.delenv("BV_BACKUP_BUCKET", raising=False)
    with pytest.raises(CommandError, match="No destination"):
        call_command("backup_data")


def test_restore_check_command_proves_a_file_and_rejects_a_missing_one(dump, capsys, tmp_path):
    call_command("restore_check", str(dump[0]))
    assert "restore ok" in capsys.readouterr().out
    with pytest.raises(CommandError, match="does not exist"):
        call_command("restore_check", str(tmp_path / "nope.json.gz"))


def test_a_dump_file_is_valid_gzip_json(dump):
    with gzip.open(dump[0], "rt", encoding="utf-8") as handle:
        assert isinstance(json.load(handle), list)
