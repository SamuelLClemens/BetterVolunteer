"""A team member checks a volunteer in and out at the table (P2): the card's number or token names the person, the team member decides, and the hours are verified by that team member."""

from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from apps.core import paper
from apps.hours import clock, teamentry
from apps.hours.services import MIN_ENTRY_MINUTES, RuleError, format_duration
from apps.levels import printcard

from . import services
from .models import CheckIn


def _on():
    if not paper.settings().team_scan_enabled:
        raise RuleError(_("Scanning cards at the table is not open yet."))


def volunteer_for(text):
    """The person a typed card number or scanned print link names, or a RuleError that says nothing about who exists."""
    card, kind = printcard.card_of(text)
    if card is None:
        card = printcard.card_by_typed_number(text)
    if card is None or not card.user.is_active:
        raise RuleError(_("That card was not recognised. Check the number or use the roster."))
    return card.user


def _open_window(event, now):
    if event.is_cancelled or not event.org.is_approved:
        raise RuleError(_("This volunteer day is not open."))
    if not event.starts_at - services.EARLY <= now <= event.ends_at + services.LATE:
        raise RuleError(_("Check-in is not open for this day."))


@transaction.atomic
def check_in(actor, event, volunteer, now=None):
    _on()
    now = now or timezone.now()
    teamentry._guard(actor, event, volunteer)
    _open_window(event, now)
    row, created = CheckIn.objects.get_or_create(
        event=event,
        user=volunteer,
        defaults={"checked_in_at": now, "in_method": "team", "checked_in_by": actor.user},
    )
    if not created:
        raise RuleError(_("This person is already checked in."))
    return row


@transaction.atomic
def check_out(actor, event, volunteer, now=None):
    _on()
    now = now or timezone.now()
    teamentry._guard(actor, event, volunteer)
    row = CheckIn.objects.select_for_update().filter(event=event, user=volunteer).first()
    if row is None or not row.is_open:
        raise RuleError(_("This person is not checked in."))
    start = max(row.checked_in_at, event.starts_at)
    end = min(now, event.ends_at)
    minutes = int((end - start).total_seconds() // 60)
    row.checked_out_at, row.out_method = now, "team"
    if minutes < MIN_ENTRY_MINUTES:
        note = _("Less than %(time)s, so no hours were recorded.")
        row.outcome = "no_hours"
        row.note = note % {"time": format_duration(MIN_ENTRY_MINUTES)}
    else:
        row.entry = teamentry.enter(
            actor, event, volunteer, clock.after(start, minutes, event.timezone), "team"
        )
        row.outcome = "verified"
    row.save()
    return row
