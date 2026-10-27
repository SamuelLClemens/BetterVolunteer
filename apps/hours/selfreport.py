"""Self-reported hours at an unclaimed nonprofit (G1b): noted by the volunteer, seen by nobody else, counted toward nothing until the nonprofit has joined and a coordinator verifies them."""

from urllib.parse import quote

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Sum
from django.utils.translation import gettext as _

from apps.accounts import services as accounts
from apps.orgs.registry import listing
from apps.orgs.services import RuleError

from . import services
from .models import ACTIVE, HourEntry, SelfReportedHours

MAX_WAITING_PER_NONPROFIT = 10  # the same brakes as hours at a claimed nonprofit (`services`)
MAX_WAITING = 30


def of_user(user):
    """The person's own notes that were not sent or withdrawn, newest date first; each carries `page_state` ("unclaimed", "waiting" or "claimed") and `claimed_org`, the nonprofit once it has joined."""
    rows = list(SelfReportedHours.objects.filter(user=user, status="reported"))
    joined = {}
    for row in rows:
        key = (row.country, row.identifier)
        if key not in joined:
            joined[key] = listing.state(*key)
        row.page_state, row.claimed_org = joined[key]
    return rows


def waiting_minutes(user):
    """Minutes noted and not yet sent: shown to the person, never added to a verified or waiting total."""
    mine = SelfReportedHours.objects.filter(user=user, status="reported")
    return mine.aggregate(total=Sum("minutes"))["total"] or 0


@transaction.atomic
def report(user, country, number, worked_on, minutes, description=""):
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
    """Once the nonprofit has joined, hand the note to its team as ordinary waiting hours.

    This goes through `services.log`, so every limit for a claimed nonprofit applies (for example the 60 days
    back); a team member verifies or declines the entry as any other. Nothing counts before that.
    """
    row = SelfReportedHours.objects.select_for_update().get(pk=row.pk)
    if row.user_id != user.pk:
        raise RuleError(_("These are not your hours."))
    if row.status != "reported":
        raise RuleError(_("Only hours that are still unsent can be sent."))
    org = listing.state(row.country, row.identifier)[1]
    if org is None:
        raise RuleError(
            _(
                "This nonprofit has not joined Better Volunteer yet, so nobody can verify these hours."
            )
        )
    entry = services.log(user, org, row.worked_on, row.minutes, row.description)
    row.status, row.entry = "sent", entry
    row.save(update_fields=["status", "entry"])
    return entry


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
        }
        for row in SelfReportedHours.objects.filter(user=user)
    ]
