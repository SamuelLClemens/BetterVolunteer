"""Self-reported hours at an unclaimed nonprofit (G1b): noted by the volunteer, seen by nobody else, counted toward nothing until the nonprofit has joined and a coordinator verifies them. When it joins, each ticked note is sent once (H1)."""

import logging
from urllib.parse import quote

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Sum
from django.utils.translation import gettext as _

from apps.accounts import services as accounts
from apps.orgs.registry import listing
from apps.orgs.services import RuleError

from . import notices, services
from .models import ACTIVE, HourEntry, SelfReportedHours

MAX_WAITING_PER_NONPROFIT = 10  # the same brakes as hours at a claimed nonprofit (`services`)
MAX_WAITING = 30
logger = logging.getLogger(__name__)


def of_user(user):
    """The person's own notes that were not sent or withdrawn, newest date first; each carries `page_state` ("unclaimed", "waiting" or "claimed"), `claimed_org`, the nonprofit once it has joined, and `held`, what still stops it being sent there ("" when nothing does)."""
    rows = list(SelfReportedHours.objects.filter(user=user, status="reported"))
    joined = {}
    for row in rows:
        key = (row.country, row.identifier)
        if key not in joined:
            joined[key] = listing.state(*key)
        row.page_state, row.claimed_org = joined[key]
        row.held = why_waiting(user, row, row.claimed_org) if row.claimed_org else ""
    return rows


def why_waiting(user, row, org):
    """The first limit `services.log` would refuse this note for at the nonprofit that has joined, as a sentence, or "" when it can be sent now. Asked on every read and never stored, so it clears the moment the limit does."""
    try:
        services.check_new(user, org, row.worked_on, row.minutes, noted_on=row.created_at.date())
    except RuleError as error:
        return str(error)
    return ""


def waiting_minutes(user):
    """Minutes noted and not yet sent: shown to the person, never added to a verified or waiting total."""
    mine = SelfReportedHours.objects.filter(user=user, status="reported")
    return mine.aggregate(total=Sum("minutes"))["total"] or 0


@transaction.atomic
def report(user, country, number, worked_on, minutes, description="", send_on_join=True):
    """Note hours at an active register entry that no approved nonprofit has claimed. They wait for the nonprofit to join."""
    get_user_model().objects.select_for_update().get(
        pk=user.pk
    )  # one person's notes, one at a time
    found = listing.lookup(country, number)
    if found is None:
        raise RuleError(_("This nonprofit is not in the official register."))
    adapter, match = found
    if listing.state(adapter.country, match.identifier)[1] is not None:
        raise RuleError(
            _("This nonprofit has joined Better Volunteer. Log your hours with it instead.")
        )
    services.check_date(worked_on)
    services.check_minutes(minutes)
    mine = SelfReportedHours.objects.filter(user=user, status="reported")
    same = mine.filter(
        country=adapter.country, identifier=match.identifier, worked_on=worked_on, minutes=minutes
    )
    if same.exists():
        raise RuleError(_("You already noted exactly these hours."))
    on_day = (
        HourEntry.objects.filter(user=user, status__in=ACTIVE, worked_on=worked_on).aggregate(
            total=Sum("minutes")
        )["total"]
        or 0
    )
    on_day += mine.filter(worked_on=worked_on).aggregate(total=Sum("minutes"))["total"] or 0
    if on_day + minutes > services.MAX_DAY_MINUTES:
        raise RuleError(
            _("A day has room for at most %(time)s of volunteering, and you have logged %(done)s.")
            % {
                "time": services.format_duration(services.MAX_DAY_MINUTES),
                "done": services.format_duration(on_day),
            }
        )
    here = mine.filter(country=adapter.country, identifier=match.identifier)
    if mine.count() >= MAX_WAITING or here.count() >= MAX_WAITING_PER_NONPROFIT:
        raise RuleError(_("Too many of your notes are waiting. Please withdraw some first."))
    return SelfReportedHours.objects.create(
        user=user,
        country=adapter.country,
        identifier=match.identifier,
        org_name=match.name[:200],
        worked_on=worked_on,
        minutes=minutes,
        description=description.strip()[:200],
        send_on_join=send_on_join,
    )


@transaction.atomic
def withdraw(user, row):
    """Take back a note that was not sent."""
    row = SelfReportedHours.objects.select_for_update().get(pk=row.pk)
    if row.user_id != user.pk:
        raise RuleError(_("These are not your hours."))
    if row.status != "reported":
        raise RuleError(_("Only hours that are still unsent can be withdrawn."))
    row.status = "withdrawn"
    row.save(update_fields=["status"])


@transaction.atomic
def send(user, row):
    """The volunteer sends one note by hand once the nonprofit has joined (the way for a note left unticked, or one a limit held back)."""
    if row.user_id != user.pk:
        raise RuleError(_("These are not your hours."))
    return _send(row)


@transaction.atomic
def _send(row, org=None):
    """Hand one unsent note to the team of the nonprofit that has joined, as ordinary waiting hours.

    The note's row is locked and then marked sent, so two sends (a retry, a second approval, a tap at the same
    moment) cannot both pass: each note becomes one entry, once. `services.log` applies every limit for a claimed
    nonprofit, but counts the 60 days from the day the note was written (owner decision 6, 2026-10-30), so a
    note stays sendable however long the nonprofit took. A team member verifies or declines it as any other.
    """
    row = (
        SelfReportedHours.objects.select_for_update(of=("self",))
        .select_related("user")
        .get(pk=row.pk)
    )
    if row.status != "reported":
        raise RuleError(_("Only hours that are still unsent can be sent."))
    org = org or listing.state(row.country, row.identifier)[1]
    if org is None:
        raise RuleError(
            _(
                "This nonprofit has not joined Better Volunteer yet, so nobody can verify these hours."
            )
        )
    entry = services.log(
        row.user,
        org,
        row.worked_on,
        row.minutes,
        row.description,
        noted_on=row.created_at.date(),
    )
    row.status, row.entry = "sent", entry
    row.save(update_fields=["status", "entry"])
    return entry


def send_for_claim(org):
    """A nonprofit's claim was approved: send each ticked, unsent note at its register number, oldest first.

    Returns (sent, waiting). A note that a limit still stops stays waiting, untouched, for its volunteer, who is told
    why on `/hours/` and may send it by hand once the limit clears. Running this again sends nothing twice.
    """
    claim = getattr(org, "registry_claim", None)
    if org.kind != "nonprofit" or claim is None:
        return 0, 0
    rows = SelfReportedHours.objects.filter(
        country=claim.country, identifier=claim.identifier, status="reported", send_on_join=True
    ).order_by("worked_on", "id")
    sent = waiting = 0
    per_member = {}
    for row in list(rows):
        try:
            _send(row, org)
        except RuleError:
            waiting += 1
        else:
            sent += 1
            count, minutes = per_member.get(row.user_id, (0, 0))
            per_member[row.user_id] = (count + 1, minutes + row.minutes)
    notices.notes_sent(org, per_member)
    return sent, waiting


def on_approved(sender, org, **kwargs):
    """The receiver for the organization's approval signal (connected in `apps.py`)."""
    sent, waiting = send_for_claim(org)
    logger.info(
        "claim approved for organization %s: %s notes sent, %s waiting", org.pk, sent, waiting
    )


def invite_links(name, page_url):
    """The coordinator invite as a message and its three ways out: the page link, WhatsApp and a text message.

    The message holds the nonprofit's public name and its public page, nothing about the volunteer; each
    link opens the person's own app with the text filled in, and nothing leaves this server.
    """
    text = _(
        "I volunteer with %(name)s. Please claim its page on Better Volunteer so you can verify my volunteer hours: %(url)s"
    ) % {"name": name, "url": page_url}
    return {
        "text": text,
        "whatsapp": f"https://wa.me/?text={quote(text, safe='')}",
        "sms": f"sms:?&body={quote(text, safe='')}",
    }


@accounts.exporter("self_reported_hours")
def export(user):
    """Part of "Download my data": every note, with its state."""
    return [
        {
            "nonprofit": row.org_name,
            "register": f"{row.country} {row.identifier}",
            "date": row.worked_on.isoformat(),
            "minutes": row.minutes,
            "description": row.description,
            "status": row.status,
            "send_on_join": row.send_on_join,
        }
        for row in SelfReportedHours.objects.filter(user=user)
    ]
