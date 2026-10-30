"""Backups of everything people entered: a compressed JSON dump with a row-count manifest, a restore drill, and delivery to a private bucket."""

import gzip
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

from django.apps import apps
from django.conf import settings
from django.core.management import call_command
from django.db import connection, transaction

# Left out: content types and permissions are rebuilt by migrate, sessions only hold who is signed in, and the
# registers (about 1.25 million public rows nobody entered, reloaded by scripts/load-registry.sh) ran the job out of memory.
EXCLUDED = ["contenttypes", "auth.permission", "sessions", "orgs.registryentry"]
# Runs in a child process whose DATABASE_URL points at a scratch SQLite file, so it can never touch the real database.
RESTORE_SCRIPT = """
import json, sys, django
django.setup()
from django.core.management import call_command
from django.db import connection
from apps.core import backup
assert connection.vendor == "sqlite", "the restore drill only runs on a scratch SQLite file"
call_command("migrate", verbosity=0)
call_command("loaddata", sys.argv[1], verbosity=0)
print(json.dumps({m._meta.label_lower: m.objects.count() for m in backup.dumped_models()}))
"""


class RestoreFailed(Exception):
    """The dump could not be loaded into the scratch database."""


def missing_tables():
    """Models whose table the database does not have yet. The backup before migrating runs the release being deployed against the schema still in production, so a model that release adds has no table, and no rows, until migrate runs."""
    existing = set(connection.introspection.table_names())
    return [
        model._meta.label_lower for model in dumped_models() if model._meta.db_table not in existing
    ]


def write_dump(directory, label="daily", now=None):
    """Dump every table people write to; returns (dump path, manifest path). Postgres reads one snapshot."""
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    stamp = (now or datetime.now(UTC)).strftime("%Y%m%dT%H%M%SZ")
    name = f"bv-{label}-{stamp}"
    plain, dump = directory / f"{name}.json", directory / f"{name}.json.gz"
    outermost = (
        not connection.in_atomic_block
    )  # a caller's transaction has run queries already: too late to choose
    with transaction.atomic():
        if outermost and connection.vendor == "postgresql":
            connection.cursor().execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
        call_command(
            "dumpdata",
            exclude=[*EXCLUDED, *missing_tables()],
            use_natural_foreign_keys=True,
            output=str(plain),
            verbosity=0,
        )
    with plain.open("rb") as source, gzip.open(dump, "wb") as target:
        shutil.copyfileobj(source, target)
    plain.unlink()
    manifest = directory / f"{name}.manifest.json"
    manifest.write_text(
        json.dumps(
            {
                "created": stamp,
                "label": label,
                "file": dump.name,
                "bytes": dump.stat().st_size,
                "sha256": hashlib.sha256(dump.read_bytes()).hexdigest(),
                "rows": row_counts(dump),
            },
            indent=2,
        )
    )
    return dump, manifest


def row_counts(dump):
    """Rows per model inside a dump file."""
    with gzip.open(dump, "rt", encoding="utf-8") as handle:
        return dict(sorted(Counter(row["model"] for row in json.load(handle)).items()))


def dumped_models():
    """The models a dump holds: all but the excluded ones (a model with no rows is simply absent from the file)."""
    skip = {label.lower() for label in EXCLUDED}
    return [
        model
        for model in apps.get_models()
        if not model._meta.proxy
        and model._meta.label_lower not in skip
        and model._meta.app_label not in skip
    ]


def restore_counts(dump):
    """Restore the dump into an empty scratch SQLite database built by migrate; return rows per model."""
    with tempfile.TemporaryDirectory() as tmp:
        env = {**os.environ, "DATABASE_URL": f"sqlite:///{tmp}/scratch.sqlite3"}
        done = subprocess.run(  # noqa: S603 (fixed script; the one argument is a file this process wrote or was given)
            [sys.executable, "-c", RESTORE_SCRIPT, str(dump)],
            cwd=settings.BASE_DIR,
            env=env,
            capture_output=True,
            text=True,
        )
    if done.returncode:
        raise RestoreFailed(
            "loading the dump failed: " + " | ".join(done.stderr.strip().splitlines()[-2:])[:400]
        )
    return json.loads(done.stdout.strip().splitlines()[-1])


def compare(expected, restored):
    """{model: (in file, restored)} for every model whose row count differs."""
    labels = sorted(set(expected) | {label for label, count in restored.items() if count})
    return {
        label: (expected.get(label, 0), restored.get(label, 0))
        for label in labels
        if expected.get(label, 0) != restored.get(label, 0)
    }


def restore_check(dump):
    """The drill: an empty result means the file is complete and loads. A real restore is the same two steps
    (migrate, loaddata) against a new, empty database."""
    return compare(row_counts(dump), restore_counts(dump))


def split_bucket(target):
    """`gs://bucket/prefix` -> (bucket, prefix)."""
    bucket, _, prefix = target.removeprefix("gs://").partition("/")
    return bucket, prefix.strip("/")


def storage_bucket(name):
    from google.cloud import storage

    return storage.Client().bucket(name)


def deliver(paths, target):
    """Copy the files to a folder, or upload them to `gs://bucket[/prefix]` (the runtime service account may only create objects)."""
    if not target.startswith("gs://"):
        folder = Path(target)
        folder.mkdir(parents=True, exist_ok=True)
        return [str(shutil.copy(path, folder / Path(path).name)) for path in paths]
    name, prefix = split_bucket(target)
    bucket = storage_bucket(name)
    uploaded = []
    for path in paths:
        key = "/".join(part for part in (prefix, Path(path).name) if part)
        bucket.blob(key).upload_from_filename(str(path))
        uploaded.append(f"gs://{name}/{key}")
    return uploaded


def fetch(source, directory):
    """A local path, or a `gs://` object downloaded into `directory`."""
    if not source.startswith("gs://"):
        return Path(source)
    name, key = split_bucket(source)
    local = Path(directory) / Path(key).name
    storage_bucket(name).blob(key).download_to_filename(str(local))
    return local
