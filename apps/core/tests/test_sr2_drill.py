"""The restore drill (SR2): newest copy, file proof, refusal of any target that is not an empty drill database, row counts against the manifest."""

import gzip
import hashlib
import json
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError

from apps.core import backup, drill

KEYS = [
    "daily/bv-daily-20261129T021700Z.json.gz",
    "daily/bv-daily-20261129T021700Z.manifest.json",
    "scheduled/bv-scheduled-20261130T060000Z.json.gz",
    "scheduled/bv-scheduled-20261130T060000Z.manifest.json",
    "pre-migrate/bv-pre-migrate-20261130T043000Z.manifest.json",
    "notes/readme.txt",
]


def test_the_newest_manifest_wins_whatever_its_label():
    key, when = drill.newest(KEYS)
    assert key == "scheduled/bv-scheduled-20261130T060000Z.manifest.json"
    assert when == datetime(2026, 11, 30, 6, 0, tzinfo=UTC)


def test_no_manifest_means_no_copy():
    assert drill.newest(["daily/readme.txt", "x/bv-daily-20261129T021700Z.json.gz"]) == (None, None)
    assert drill.newest([]) == (None, None)


def test_age_is_in_whole_minutes():
    when = datetime(2026, 11, 30, 6, 0, tzinfo=UTC)
    assert drill.age_minutes(when, when + timedelta(hours=5, minutes=59, seconds=30)) == 359


def fake_connection(monkeypatch, vendor="postgresql", name="bv_drill", tables=()):
    fake = SimpleNamespace(
        vendor=vendor,
        settings_dict={"NAME": name},
        introspection=SimpleNamespace(table_names=lambda: list(tables)),
    )
    monkeypatch.setattr(drill, "connection", fake)


def test_the_live_database_is_refused_because_it_is_not_named_for_the_drill(monkeypatch):
    fake_connection(monkeypatch, name="neondb")
    with pytest.raises(drill.DrillRefused, match="not named for the drill"):
        drill.check_target()


def test_a_database_with_tables_is_refused_and_nothing_is_dropped(monkeypatch):
    fake_connection(monkeypatch, tables=["accounts_user"])
    monkeypatch.setattr(
        drill, "drop_everything", lambda: pytest.fail("a refused target must not be touched")
    )
    with pytest.raises(drill.DrillRefused, match="not empty"):
        drill.check_target()


def test_only_postgresql_is_accepted(monkeypatch):
    fake_connection(monkeypatch, vendor="sqlite")
    with pytest.raises(drill.DrillRefused, match="PostgreSQL"):
        drill.check_target()


def test_an_empty_drill_database_is_accepted(monkeypatch):
    fake_connection(monkeypatch)
    drill.check_target()


def make_copy(tmp_path, rows=None, **overrides):
    dump = tmp_path / "bv-daily-20261130T060000Z.json.gz"
    with gzip.open(dump, "wt") as handle:
        json.dump([{"model": "accounts.user", "pk": 1, "fields": {}}], handle)
    manifest = {
        "file": dump.name,
        "bytes": dump.stat().st_size,
        "sha256": hashlib.sha256(dump.read_bytes()).hexdigest(),
        "rows": rows or {"accounts.user": 1},
        **overrides,
    }
    return dump, manifest


def test_a_file_that_differs_from_its_manifest_is_refused(tmp_path):
    dump, manifest = make_copy(tmp_path, sha256="0" * 64)
    with pytest.raises(drill.DrillRefused, match="SHA-256"):
        drill.verify_file(dump, manifest)
    dump, manifest = make_copy(tmp_path, bytes=1)
    with pytest.raises(drill.DrillRefused, match="size"):
        drill.verify_file(dump, manifest)
    drill.verify_file(*make_copy(tmp_path))


def stub_database(monkeypatch, restored=None, order=None):
    order = order if order is not None else []
    fake_connection(monkeypatch)
    monkeypatch.setattr(drill, "drop_everything", lambda: order.append("drop"))
    monkeypatch.setattr(
        drill, "restore", lambda dump, manifest: order.append("restore") or (restored or {})
    )
    return order


def test_a_good_drill_reports_counts_seconds_and_age_and_drops_everything(tmp_path, monkeypatch):
    order = stub_database(monkeypatch)
    ticks = iter([100.0, 142.34])
    report = drill.run(*make_copy(tmp_path), age=95, max_age_minutes=420, clock=lambda: next(ticks))
    assert report == {
        "drill": "ok",
        "copy_age_minutes": 95,
        "restore_seconds": 42.3,
        "models": 1,
        "rows": 1,
    }
    assert order == ["restore", "drop"]


def test_a_count_that_differs_from_the_manifest_fails_and_still_drops(tmp_path, monkeypatch):
    order = stub_database(monkeypatch, restored={"accounts.user": (1, 0)})
    with pytest.raises(drill.DrillRefused, match=r"accounts.user manifest 1 restored 0"):
        drill.run(*make_copy(tmp_path), age=5, max_age_minutes=420)
    assert order == ["restore", "drop"]


def test_a_failing_restore_still_drops_what_it_made(tmp_path, monkeypatch):
    order = stub_database(monkeypatch)

    def boom(dump, manifest):
        raise RuntimeError("loaddata failed")

    monkeypatch.setattr(drill, "restore", boom)
    monkeypatch.setattr(drill, "drop_everything", lambda: order.append("drop"))
    with pytest.raises(RuntimeError):
        drill.run(*make_copy(tmp_path), age=5, max_age_minutes=420)
    assert order == ["drop"]


def test_a_stale_copy_fails_before_anything_is_restored(tmp_path, monkeypatch):
    order = stub_database(monkeypatch)
    with pytest.raises(drill.DrillRefused, match="601 minutes old"):
        drill.run(*make_copy(tmp_path), age=601, max_age_minutes=420)
    assert order == []


def test_age_check_can_be_turned_off(tmp_path, monkeypatch):
    stub_database(monkeypatch)
    assert drill.run(*make_copy(tmp_path), age=9999, max_age_minutes=0)["drill"] == "ok"


def test_the_target_is_checked_before_any_restore_and_a_refusal_drops_nothing(
    tmp_path, monkeypatch
):
    order = stub_database(monkeypatch)
    fake_connection(monkeypatch, name="neondb")
    with pytest.raises(drill.DrillRefused):
        drill.run(*make_copy(tmp_path), age=5, max_age_minutes=420)
    assert order == []


@pytest.mark.django_db
def test_restore_counts_match_a_real_manifest(tmp_path):
    """migrate, loaddata and the count, on a real dump of a few people (the test database stands in for the empty one)."""
    for n in range(3):
        get_user_model().objects.create_user(f"person{n}@example.com")
    dump, manifest_path = backup.write_dump(tmp_path, "daily")
    manifest = json.loads(manifest_path.read_text())
    assert drill.restore(dump, manifest) == {}
    manifest["rows"]["accounts.user"] += 1
    assert drill.restore(dump, manifest) == {"accounts.user": (4, 3)}


def test_the_command_needs_a_bucket(monkeypatch):
    monkeypatch.delenv("BV_BACKUP_BUCKET", raising=False)
    with pytest.raises(CommandError, match="No bucket"):
        call_command("restore_drill")


def test_the_command_turns_a_refusal_into_a_failed_job(monkeypatch):
    def refuse(*args, **kwargs):
        raise drill.DrillRefused("the bucket holds no backup")

    monkeypatch.setattr(drill, "fetch_newest", refuse)
    with pytest.raises(CommandError, match="Restore drill failed: the bucket holds no backup"):
        call_command("restore_drill", bucket="example-bucket")


def test_the_command_prints_the_report_as_one_line_of_counts(monkeypatch, tmp_path, capsys):
    dump, manifest = make_copy(tmp_path)
    monkeypatch.setattr(
        drill, "fetch_newest", lambda bucket, work: (dump, manifest, "gs://example-bucket/x", 12)
    )
    monkeypatch.setattr(
        drill, "run", lambda *args, **kwargs: {"drill": "ok", "copy_age_minutes": 12}
    )
    call_command("restore_drill", bucket="example-bucket", max_age_hours=7)
    line = json.loads(capsys.readouterr().out.strip())
    assert line == {"drill": "ok", "copy_age_minutes": 12, "copy": "gs://example-bucket/x"}
