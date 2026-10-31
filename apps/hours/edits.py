"""Edit with history (H3): a waiting entry is edited in place by its volunteer, a verified one is corrected by asking, and every change keeps its old and new values; a decided entry is never rewritten."""

from zoneinfo import ZoneInfo

from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils.formats import date_format
from django.utils.translation import gettext as _

from apps.orgs.services import RuleError

from . import clock, services
from .models import HourAudit, HourEntry

SHOWN = 100  # characters of a description kept in one trail line, old or new


def can_edit(entry):
    """A waiting entry the volunteer wrote by hand. A check-in's entry is evidence, so it is withdrawn and logged again instead."""
    return entry.status == "pending" and entry.source == "manual"


def open_correction(entry):
    """The correction of this entry that waits for the team, or None."""
    return entry.corrections.filter(status="pending").first()


def basis(entry):
    """The day an edit's 60 days run from: the day the entry was submitted (or noted), when it was within the limit."""
    return entry.noted_on or entry.created_at.date()


def _span(starts_at, ends_at, tz):
    """ "09:00 – 11:00" on the clock the hours were told on, or a word for hours logged by length only."""
    if not starts_at:
        return _("not given")
    zone = ZoneInfo(tz)
    return f"{clock.show(starts_at.astimezone(zone).time())} – {clock.show(ends_at.astimezone(zone).time())}"


def _short(text):
    return (text[:SHOWN] + "…" if len(text) > SHOWN else text) or _("none")


def changes(entry, worked_on, minutes, description, window):
    """One sentence for each field that differs, with the old and the new value in words (so they read the same in a right-to-left page); empty when nothing changed."""
    lines = []

    def add(label, old, new):
        lines.append(
            (_("%(field)s: was %(old)s, now %(new)s") % {"field": label, "old": old, "new": new})[
                :300
            ]
        )

    if worked_on != entry.worked_on:
        add(
            _("Date"),
            date_format(entry.worked_on, "DATE_FORMAT"),
            date_format(worked_on, "DATE_FORMAT"),
        )
    if minutes != entry.minutes:
        add(_("Length"), services.format_duration(entry.minutes), services.format_duration(minutes))
    if window is not None and (window.starts_at, window.ends_at) != (
        entry.starts_at,
        entry.ends_at,
    ):
        add(_("Time"), _span(entry.starts_at, entry.ends_at, entry.tz), _span(*window))
    if description != entry.description:
        add(_("Description"), _short(entry.description), _short(description))
    return lines


def _lock(user, entry):
    """One person's entries, one at a time (as `services.log`), then the entry itself, which must be theirs."""
    get_user_model().objects.select_for_update().get(pk=user.pk)
    entry = (
        HourEntry.objects.select_for_update(
            of=("self",)
        )  # the joined event may be empty: PostgreSQL cannot lock that side
        .select_related("org", "event")
        .get(pk=entry.pk)
    )
    if entry.user_id != user.pk:
        raise RuleError(_("These are not your hours."))
    return entry


@transaction.atomic
def edit(user, entry, worked_on, minutes, description="", window=None):
    """Change a waiting entry in place. Each changed field adds a trail line with its old and new value; the limits for new hours apply, not counting the entry itself (nor the one it corrects)."""
    entry = _lock(user, entry)
    if entry.status != "pending":
        raise RuleError(
            _("Only hours that are still waiting can be edited. Verified hours can be corrected.")
        )
    if not can_edit(entry):
        raise RuleError(
            _("Hours from a check-in cannot be edited. Withdraw them and log them by hand.")
        )
    description = description.strip()[:200]
    lines = changes(entry, worked_on, minutes, description, window)
    if not lines:
        raise RuleError(_("Nothing changed."))
    ignore = tuple(pk for pk in (entry.pk, entry.corrects_id) if pk)
    services.check_new(
        user, entry.org, worked_on, minutes, entry.event, basis(entry), window, ignore
    )
    entry.worked_on, entry.minutes, entry.description = worked_on, minutes, description
    fields = ["worked_on", "minutes", "description"]
    if window is not None:
        entry.starts_at, entry.ends_at, entry.tz = window
        fields += ["starts_at", "ends_at", "tz"]
    entry.save(update_fields=fields)
    for line in lines:
        HourAudit.objects.create(entry=entry, actor=user, action="edited", note=line)
    return entry


@transaction.atomic
def ask_to_correct(user, entry, worked_on, minutes, description="", window=None):
    """Ask the team to replace a verified entry with new values: a new waiting entry linked to it. The verified one keeps counting until the team verifies the new one (`corrected.settle` then marks it Corrected); a decline leaves it standing. Returns the new entry."""
    entry = _lock(user, entry)
    if entry.status != "verified":
        raise RuleError(_("Only verified hours can be corrected. Waiting hours can be edited."))
    if open_correction(entry) is not None:
        raise RuleError(_("A correction of these hours is already waiting for the team."))
    description = description.strip()[:200]
    lines = changes(entry, worked_on, minutes, description, window)
    if not lines:
        raise RuleError(_("Nothing changed."))
    services.check_new(user, entry.org, worked_on, minutes, entry.event, None, window, (entry.pk,))
    new = HourEntry.objects.create(
        user=user,
        org=entry.org,
        event=entry.event,
        worked_on=worked_on,
        minutes=minutes,
        description=description,
        corrects=entry,
        **(window._asdict() if window else {}),
    )
    HourAudit.objects.create(
        entry=new,
        actor=user,
        action="submitted",
        note=_("Asks to correct the hours of %(date)s.")
        % {"date": date_format(entry.worked_on, "DATE_FORMAT")},
    )
    for line in lines:
        HourAudit.objects.create(entry=entry, actor=user, action="asked", note=line)
    return new
