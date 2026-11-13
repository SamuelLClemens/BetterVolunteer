"""Pictures and backup records: the default only lists, a copy moves exactly the objects the Israeli rows point at (not the others), sizes and checksums are compared, the target must be private, and the source bucket is never changed."""

import json
import os
import sys
import time
from pathlib import Path

import pytest
from django.core.management.base import CommandError

from apps.countrysplit import databases
from apps.countrysplit.tests import world
from apps.countrysplit.tests.helpers import run

SRC = databases.SOURCE
FAKE = Path(__file__).with_name("fakegcloud.py")
SOURCE, TARGET = "gs://bv-images-4817", "gs://bv-images-il-4817"


@pytest.fixture
def buckets(pair, tmp_path, monkeypatch):
    """The world on the source, two fake buckets, and a fake gcloud first on PATH."""
    pair.build(SRC)
    world.make()
    pair.build(None)
    root = tmp_path / "gcs"
    (root / "bv-images-4817" / "images").mkdir(parents=True)
    (root / "bv-images-il-4817" / "images").mkdir(parents=True)
    (tmp_path / "bin").mkdir()
    stub = tmp_path / "bin" / "gcloud"
    stub.write_text(f'#!/bin/bash\nexec "{sys.executable}" "{FAKE}" "$@"\n')
    stub.chmod(0o755)
    monkeypatch.setenv("FAKE_GCS", str(root))
    monkeypatch.setenv("GCLOUD_BIN", str(stub))
    return root


def put(root, key, size, bucket="bv-images-4817"):
    (root / bucket / "images" / f"{key}.jpg").write_bytes(b"x" * size)


def listing(root):
    return sorted(p.name for p in (root / "bv-images-il-4817" / "images").glob("*"))


def calls(root):
    return (root / "calls.log").read_text()


def test_the_default_only_lists(buckets):
    put(buckets, "a" * 32, 1234)
    put(buckets, "b" * 32, 567)
    out = run("images")
    assert "pictures the moving rows point at: 2" in out and "to copy: 2" in out
    assert f"copy images/{'a' * 32}.jpg" in out
    assert listing(buckets) == []
    assert "storage cp" not in calls(buckets)


def test_a_copy_moves_exactly_the_wanted_objects_and_checks_them(buckets):
    put(buckets, "a" * 32, 1234)
    put(buckets, "b" * 32, 567)
    put(buckets, "c" * 32, 99)  # a United States picture: not referenced by an Israeli row
    out = run("images", apply=True)
    assert listing(buckets) == [f"{'a' * 32}.jpg", f"{'b' * 32}.jpg"]
    assert "sizes and checksums match" in out
    log = calls(buckets)
    assert log.count("storage cp") == 2
    assert "acl" not in log.lower() and "public" not in log.replace("buckets describe", "")
    assert not [
        ln for ln in log.splitlines() if ln.split()[1] in ("rm", "mv", "delete", "update")
    ]  # the source is only read
    assert len(list((buckets / "bv-images-4817" / "images").glob("*"))) == 3
    assert "copied 0" in run("images", apply=True)  # a second run copies nothing


def test_a_picture_named_by_a_row_but_missing_from_the_source_is_reported(buckets):
    put(buckets, "a" * 32, 1234)
    out = run("images", apply=True)
    assert f"MISSING in source: images/{'b' * 32}.jpg" in out
    assert listing(buckets) == [f"{'a' * 32}.jpg"]


def test_a_wrong_size_fails_the_check(buckets):
    put(buckets, "a" * 32, 1234)
    put(buckets, "b" * 32, 600)  # the row says 567
    with pytest.raises(CommandError, match="do not match"):
        run("images", apply=True)


def test_a_changed_copy_fails_the_check_and_is_never_overwritten(buckets):
    put(buckets, "a" * 32, 1234)
    put(buckets, "b" * 32, 567)
    run("images", apply=True)
    (buckets / "bv-images-il-4817" / "images" / f"{'a' * 32}.jpg").write_bytes(b"y" * 1234)
    with pytest.raises(CommandError, match="do not match"):
        run("images", check=True)
    with pytest.raises(CommandError, match="do not match"):
        run(
            "images", apply=True
        )  # an object already in the target is left as it is, so the check keeps failing


def test_a_public_target_is_refused_before_anything_is_copied(buckets):
    put(buckets, "a" * 32, 1234)
    (buckets / "bv-images-il-4817" / ".public").write_text("")
    with pytest.raises(CommandError, match="public access prevention"):
        run("images", apply=True)
    assert "storage cp" not in calls(buckets)


def test_the_same_bucket_twice_is_refused(buckets):
    with pytest.raises(CommandError, match="same"):
        run("images", source_bucket=SOURCE, target_bucket=SOURCE)


def backups(root, age_days=0):
    for bucket, name in (("us-backups", "us.json.gz"), ("il-backups", "il.json.gz")):
        file = root / bucket / "daily" / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(b"backup")
        old = time.time() - age_days * 86400
        os.utime(file, (old, old))


def test_a_backup_record_needs_real_recent_files_and_the_restore_attestation(buckets, tmp_path):
    out = tmp_path / "record.json"
    args = ("record-backup",)
    kwargs = {
        "us": "gs://us-backups/daily/us.json.gz",
        "il": "gs://il-backups/daily/il.json.gz",
        "record_out": str(out),
    }
    with pytest.raises(CommandError, match="restore-checked"):
        run(*args, **kwargs)
    with pytest.raises(CommandError, match="failed"):
        run(*args, restore_checked=True, **kwargs)  # the files do not exist
    backups(buckets, age_days=5)
    with pytest.raises(CommandError, match="older than"):
        run(*args, restore_checked=True, **kwargs)
    assert not out.exists()
    backups(buckets)
    assert "backup record saved" in run(*args, restore_checked=True, **kwargs)
    record = json.loads(out.read_text())
    assert {o["label"] for o in record["objects"]} == {"us", "il"} and record[
        "restore_checked"
    ] is True
    assert all(o["size"] == 6 and o["crc32c"] and o["md5"] for o in record["objects"])
    assert "gs://" not in json.dumps({k: v for k, v in record.items() if k != "objects"})
