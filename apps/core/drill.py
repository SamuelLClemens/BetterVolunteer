"""The restore drill (SR2): restore the newest backup into an empty drill database, compare row counts with its manifest, time it, then drop everything."""

import hashlib
import json
import re
import time
from datetime import UTC, datetime
from pathlib import Path

from django.core.management import call_command
from django.db import connection

from apps.core import backup

STAMP = re.compile(r"bv-(?P<label>[a-z0-9-]+)-(?P<stamp>\d{8}T\d{6}Z)\.manifest\.json$")
# The drill job mounts only the drill database address, never the live one, and also refuses any database not named for it.
NAME_MARK = "drill"


class DrillRefused(Exception):
    """The drill will not run: the target is not an empty database made for it, or the copy is not good enough."""


def stamp_of(key):
    """When a manifest object was made, read from its name (`bv-<label>-<YYYYMMDDTHHMMSSZ>.manifest.json`), or None."""
    found = STAMP.search(key)
    return (
        datetime.strptime(found["stamp"], "%Y%m%dT%H%M%SZ").replace(tzinfo=UTC) if found else None
    )


def newest(keys):
    """The key of the newest manifest among these object names, with its time; (None, None) when there is none."""
    dated = [(stamp_of(key), key) for key in keys]
    dated = [pair for pair in dated if pair[0]]
    if not dated:
        return None, None
    when, key = max(dated)
    return key, when


def list_keys(bucket_name):
    """Every object name in the bucket (needs read and list access; the site's own account has neither)."""
    from google.cloud import storage

    return [blob.name for blob in storage.Client().list_blobs(bucket_name)]


def age_minutes(when, now=None):
    return int(((now or datetime.now(UTC)) - when).total_seconds() // 60)


def check_target():
    """Refuse unless the connected database is PostgreSQL, named for the drill and holds no table at all."""
    if connection.vendor != "postgresql":
        raise DrillRefused("the drill restores into PostgreSQL, the database the site runs on")
    name = str(connection.settings_dict.get("NAME", ""))
    if NAME_MARK not in name.lower():
        raise DrillRefused(
            f"the database is not named for the drill (its name must contain '{NAME_MARK}')"
        )
    tables = connection.introspection.table_names()
    if tables:
        raise DrillRefused(
            f"the drill database is not empty ({len(tables)} tables); nothing was changed"
        )


def drop_everything():
    """Leave nothing behind: no copy of personal data stays in the drill database."""
    with connection.cursor() as cursor:
        cursor.execute("DROP SCHEMA public CASCADE")
        cursor.execute("CREATE SCHEMA public")


def verify_file(dump, manifest):
    """The downloaded file is the one the manifest describes (SHA-256 and size)."""
    if hashlib.sha256(dump.read_bytes()).hexdigest() != manifest["sha256"]:
        raise DrillRefused("the file does not match the SHA-256 in its manifest")
    if dump.stat().st_size != manifest["bytes"]:
        raise DrillRefused("the file size does not match its manifest")


def restore(dump, manifest):
    """migrate, loaddata, then count: the same two steps as a real restore. Returns rows per model that differ from the manifest."""
    call_command("migrate", verbosity=0)
    call_command("createcachetable", verbosity=0)
    call_command("loaddata", str(dump), verbosity=0)
    restored = {m._meta.label_lower: m.objects.count() for m in backup.dumped_models()}
    return backup.compare(manifest["rows"], restored)


def fetch_newest(bucket_name, work, keys=None, now=None):
    """Download the newest copy and its manifest into `work`; returns (dump, manifest dict, key, age in minutes)."""
    key, when = newest(list_keys(bucket_name) if keys is None else keys)
    if key is None:
        raise DrillRefused(f"gs://{bucket_name} holds no backup")
    manifest_path = backup.fetch(f"gs://{bucket_name}/{key}", work)
    manifest = json.loads(Path(manifest_path).read_text())
    prefix = key.rsplit("/", 1)[0] + "/" if "/" in key else ""
    dump = backup.fetch(f"gs://{bucket_name}/{prefix}{manifest['file']}", work)
    return dump, manifest, f"gs://{bucket_name}/{prefix}{manifest['file']}", age_minutes(when, now)


def run(dump, manifest, age, max_age_minutes, clock=time.monotonic):
    """The drill proper, on the connected (empty) drill database. Returns the report; raises DrillRefused or on a mismatch.
    The tables are dropped whether the restore worked or not."""
    if max_age_minutes and age > max_age_minutes:
        raise DrillRefused(
            f"the newest copy is {age} minutes old; the limit is {max_age_minutes} (the 6-hourly backup is late or failing)"
        )
    verify_file(dump, manifest)
    check_target()
    started = clock()
    try:
        bad = restore(dump, manifest)
    finally:
        drop_everything()
    seconds = round(clock() - started, 1)
    if bad:
        detail = ", ".join(f"{m} manifest {a} restored {b}" for m, (a, b) in bad.items())
        raise DrillRefused(f"row counts differ from the manifest: {detail}")
    rows = manifest["rows"]
    return {
        "drill": "ok",
        "copy_age_minutes": age,
        "restore_seconds": seconds,
        "models": len(rows),
        "rows": sum(rows.values()),
    }
