"""Helpers of the split tests: run the command, read both databases, hash a whole database."""

import hashlib
import io
import sqlite3

from django.core.management import call_command

from apps.countrysplit import databases, keys, plan, records, verify

SOURCE_KEY, TARGET_KEY = "source-site-key-for-tests", "target-site-key-for-tests"


def run(*args, **options):
    out = io.StringIO()
    call_command("countrysplit", *args, stdout=out, **options)
    return out.getvalue()


def backup_record(tmp_path):
    """A valid, fresh backup record (what record-backup writes after a real check)."""
    return _write_backup(tmp_path)


def _write_backup(tmp_path):
    path = tmp_path / "backup.json"
    records.write(
        path,
        "countrysplit-backup",
        {
            "restore_checked": True,
            "objects": [{"label": "us", "size": 10}, {"label": "il", "size": 10}],
        },
    )
    return str(path)


def verify_record(tmp_path, report):
    path = tmp_path / "verify.json"
    records.write(
        path,
        "countrysplit-verify",
        {"report": report, "selection_digest": records.digest_of_report(report)},
    )
    return str(path)


def dump_hash(alias):
    """A digest of every row of every table of a SQLite database, to prove nothing in it changed."""
    from django.db import connections  # noqa: PLC0415

    path = connections.databases[alias]["NAME"]
    raw = sqlite3.connect(path)
    try:
        return hashlib.sha256("\n".join(raw.iterdump()).encode()).hexdigest()
    finally:
        raw.close()


def state(country="IL"):
    found = plan.specs()
    return found, plan.select(databases.SOURCE, country, found)


def check(keys_=None, exact=True):
    found, selection = state()
    keys_ = keys_ or keys.Keys.read()
    return verify.run(databases.SOURCE, databases.TARGET, found, selection, keys_, exact)
