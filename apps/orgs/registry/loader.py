"""Load a country's official list into the registry table without rewriting what did not change, so a monthly refresh leaves no bloat on Neon Free."""

import itertools
from dataclasses import dataclass, field

from django.db import transaction
from django.utils import timezone

from ..models import RegistryEntry

BATCH = 2000  # rows per query; the database is a network hop away on Neon
SHRINK_LIMIT = (
    0.5  # dropping more than half of the stored rows at once is probably a failed download
)


class LoadError(Exception):
    """The load stopped before changing anything that matters; the message says why."""


@dataclass
class Counts:
    read: int = 0
    added: int = 0
    changed: int = 0
    unchanged: int = 0
    removed: int = 0
    notes: list = field(default_factory=list)


def _entry(country, row, today):
    return RegistryEntry(
        country=country,
        identifier=row.identifier,
        name=row.name,
        name_alt=row.name_alt,
        city=row.city,
        status=row.status,
        kind=row.kind,
        loaded_at=today,
    )


def _differs(old, row):
    return (old.name, old.name_alt, old.city, old.status, old.kind) != (
        row.name,
        row.name_alt,
        row.city,
        row.status,
        row.kind,
    )


def _batches(rows):
    it = iter(rows)
    while batch := list(itertools.islice(it, BATCH)):
        yield batch


def load(adapter, rows, today=None, dry_run=False, force=False, prune=True):
    """Bring the stored rows for the adapter's country in line with `rows`: add new, update changed, drop the vanished.

    Each batch commits on its own, so a stopped load leaves a usable table and the next run finishes the job.
    `prune=False` (a trial run on part of the list) never removes anything.
    """
    country, today, counts, seen = adapter.country, today or timezone.localdate(), Counts(), set()
    stored = RegistryEntry.objects.filter(country=country)
    stored_before = stored.count()
    for batch in _batches(rows):
        by_id = {row.identifier: row for row in batch}  # the last line wins if a number repeats
        counts.read += len(batch)
        seen.update(by_id)
        old = {
            e.identifier: e
            for e in RegistryEntry.objects.filter(country=country, identifier__in=list(by_id))
        }
        new = [_entry(country, row, today) for i, row in by_id.items() if i not in old]
        changed = [row for i, row in by_id.items() if i in old and _differs(old[i], row)]
        counts.added += len(new)
        counts.changed += len(changed)
        counts.unchanged += len(by_id) - len(new) - len(changed)
        if dry_run:
            continue
        with transaction.atomic():
            RegistryEntry.objects.bulk_create(new)
            for row in changed:
                RegistryEntry.objects.filter(country=country, identifier=row.identifier).update(
                    name=row.name,
                    name_alt=row.name_alt,
                    city=row.city,
                    status=row.status,
                    kind=row.kind,
                    loaded_at=today,
                )
    if not seen:
        raise LoadError(
            "The list was empty, so nothing was removed. Check the source and try again."
        )
    if not prune:
        return counts
    vanished = stored_before - (len(seen) - counts.added)  # stored rows the new list no longer has
    if not force and vanished > SHRINK_LIMIT * stored_before:
        raise LoadError(
            f"{vanished} of {stored_before} stored rows are not in the new list: a failed download? "
            "Run again with --force if the list really shrank."
        )
    counts.removed = _remove_missing(stored, seen, dry_run)
    return counts


def _remove_missing(stored, seen, dry_run):
    """Delete stored rows whose identifier is not in `seen`, walking the primary-key index 5000 at a time."""
    removed, last = 0, ""
    while True:
        chunk = list(
            stored.filter(identifier__gt=last)
            .order_by("identifier")
            .values_list("identifier", flat=True)[:5000]
        )
        if not chunk:
            return removed
        gone = [i for i in chunk if i not in seen]
        if gone and not dry_run:
            stored.filter(identifier__in=gone).delete()
        removed += len(gone)
        last = chunk[-1]
