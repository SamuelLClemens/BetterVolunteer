"""Records (CS3): small JSON files that say what was proved, and when. A verify record holds counts and digests only; a backup record names the two backup objects and says they were checked. A copy needs a fresh backup record, and the purge needs a fresh backup record and a fresh, successful verify record: without them it refuses. No record holds a name, an address or a secret."""

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

from django.core.management.base import CommandError

from . import gcloud, rows

VERSION = 1


def now():
    return datetime.now(UTC)


def write(path, kind, body):
    record = {"kind": kind, "version": VERSION, "at": now().isoformat(), **body}
    path = Path(path)
    path.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return record


def read(path, kind):
    try:
        record = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise CommandError(f"the {kind} record {path} cannot be read") from error
    if (
        not isinstance(record, dict)
        or record.get("kind") != kind
        or record.get("version") != VERSION
    ):
        raise CommandError(f"{path} is not a {kind} record of this version")
    return record


def age_problem(record, max_days, current=None):
    try:
        at = datetime.fromisoformat(record["at"])
    except (KeyError, ValueError, TypeError):
        return "the record has no time"
    if (current or now()) - at > timedelta(days=max_days):
        return f"the record is older than {max_days} day(s): make a fresh one"
    return None


def digest_of_report(report):
    """What a verify record is bound to: the digests of every table it compared."""
    return rows.digest(
        f"{label}|{t['source']}|{t['keys_source']}|{t['values_source']}"
        for label, t in sorted(report["tables"].items())
    )


def make_backup_record(path, uris, max_age_days, restore_checked):
    """Describe each named backup object (it must exist, be larger than nothing and be recent) and save the record."""
    if not restore_checked:
        raise CommandError(
            "say --restore-checked only after running restore_check on both backup files (docs/OPS.md)"
        )
    objects = []
    for label, uri in sorted(uris.items()):
        info = gcloud.describe(uri)
        size, crc, md5 = gcloud.fingerprint(info)
        created = gcloud.pick(info, "creation_time", "timeCreated", "time_created")
        if not size:
            raise CommandError(f"the {label} backup {uri} is empty or has no size")
        try:
            stamp = datetime.fromisoformat(str(created).replace("Z", "+00:00"))
        except ValueError as error:
            raise CommandError(f"the {label} backup {uri} has no creation time") from error
        if now() - stamp > timedelta(days=max_age_days):
            raise CommandError(
                f"the {label} backup {uri} is older than {max_age_days} day(s): take a new one first"
            )
        objects.append(
            {
                "label": label,
                "uri": uri,
                "size": size,
                "crc32c": crc,
                "md5": md5,
                "created": stamp.isoformat(),
            }
        )
    return write(path, "countrysplit-backup", {"restore_checked": True, "objects": objects})


def check_backup(path, max_age_days):
    record = read(path, "countrysplit-backup")
    problem = age_problem(record, max_age_days)
    labels = {o.get("label") for o in record.get("objects", []) if o.get("size")}
    if problem or record.get("restore_checked") is not True or labels != {"il", "us"}:
        raise CommandError(problem or "the backup record does not cover both databases, checked")
    return record


def check_verify(path, max_age_days, current_digest=None):
    record = read(path, "countrysplit-verify")
    problem = age_problem(record, max_age_days)
    report = record.get("report", {})
    if problem or report.get("ok") is not True:
        raise CommandError(problem or "the verify record is not a success")
    if current_digest is not None and record.get("selection_digest") != current_digest:
        raise CommandError(
            "the verify record is for other rows than the ones to move now: run verify again"
        )
    return record
