"""Purge (CS3, MASTER-PLAN 6.5 step 5): after the hold, remove the country's rows from the source database. It is a separate command that REFUSES unless it is given a fresh backup record and a fresh, successful verify record, the hold has passed since the cutover, a new verify just passed and still matches that record, and nothing it keeps points at a row it would delete. A member who also has rows that stay keeps their account and its own rows. Without the explicit flag it only prints what it would remove. It is not run by any workflow and no test runs it against anything but synthetic databases."""

from datetime import date, timedelta

from django.core.management.base import CommandError
from django.db import transaction

from . import plan, rows


def _links(found):
    return [(spec, ln) for spec in found.values() for ln in spec.links]


def deletion_set(src, found, selection):
    """{label: keys to delete}: everything selected, except a member who also has rows that stay with their own rows and pictures, and any member or picture that a row which stays still points at."""
    gone = {
        label: set(selection.ids[label])
        for label in plan.copy_order(found)
        if found[label].kind != "register"
    }
    gone[plan.USER] -= selection.dual
    for spec in found.values():
        if spec.kind in ("owned", "image"):
            owners = [ln for ln in spec.links if found[ln.target].kind == "user"]
            for pk, row in plan._rows(src, spec):
                if any(row[ln.attname] in selection.dual for ln in owners):
                    gone[spec.label].discard(pk)
    moved = True
    while moved:
        moved = False
        for spec, ln in _links(found):
            if found[ln.target].kind not in ("owned", "image", "user") or ln.target not in gone:
                continue
            mine = gone.get(spec.label, set())
            for pk, row in plan._rows(src, spec):
                value = row[ln.attname]
                if pk not in mine and value in gone[ln.target]:
                    gone[ln.target].discard(value)
                    moved = True
    return gone


def blockers(src, found, gone):
    """Rows that stay but point at a row to be deleted (what would be left hanging), by `model.field`."""
    out = {}
    for spec, ln in _links(found):
        doomed = gone.get(ln.target)
        if not doomed:
            continue
        mine = gone.get(spec.label, set())
        n = sum(
            1 for pk, row in plan._rows(src, spec) if row[ln.attname] in doomed and pk not in mine
        )
        if n:
            out[f"{spec.label}.{ln.attname}"] = n
    users = found[plan.USER].model
    for through in (users.groups.through, users.user_permissions.through):
        n = through._base_manager.using(src).filter(user_id__in=gone[plan.USER]).count()
        if n:
            out[f"{through._meta.label_lower} (permissions of a member to remove)"] = n
    return out


def check_hold(cutover, hold_days, today=None):
    try:
        day = date.fromisoformat(cutover)
    except (TypeError, ValueError) as error:
        raise CommandError(
            "give --cutover-date as YYYY-MM-DD (the day the redirect switch went on)"
        ) from error
    ready = day + timedelta(days=hold_days)
    if (today or date.today()) < ready:
        raise CommandError(
            f"the hold runs until {ready.isoformat()} ({hold_days} days after the cutover): refusing"
        )


def run(src, found, selection, gone):
    """Delete the rows, children first, with no cascade (a leftover reference stops the whole transaction)."""
    removed = {}
    with transaction.atomic(using=src):
        for label in reversed(plan.copy_order(found)):
            spec = found[label]
            if spec.kind == "register":
                removed[label] = (
                    plan.register_rows(src, selection.country).order_by()._raw_delete(src)
                )
                continue
            keys = gone[label]
            total = 0
            for part in rows.chunks(sorted(keys, key=str)):
                total += spec.model._base_manager.using(src).filter(pk__in=part)._raw_delete(src)
            removed[label] = total
    return removed
