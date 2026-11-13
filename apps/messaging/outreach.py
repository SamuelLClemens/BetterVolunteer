"""The claim invitation to a shortlisted nonprofit (slice SU1): one email, once, to the public contact address its own website published, with a demand line when real members near it follow its cause. SWITCH, OFF: `enabled` in data/supply.json; while it is off nothing here sends. The caps of M2 stay: once per register entry and per address (`queue.deliver`), the day's notice ceiling, and a daily number of outreach invitations of its own."""

from collections import Counter
from datetime import UTC, datetime, time

from django.conf import settings
from django.core.mail import EmailMessage
from django.urls import reverse
from django.utils import translation
from django.utils.translation import gettext as _

from apps.notify import mail
from apps.notify.limits import base_url
from apps.orgs import metros, shortlist, supply
from apps.orgs.registry import listing

from . import demand, queue
from .models import NonprofitInvite


def sent_today():
    """Outreach invitations made today (UTC): a refused send removes its row, so this is what the daily cap counts."""
    start = datetime.combine(mail.today(), time.min, UTC)
    return NonprofitInvite.objects.filter(kind="outreach", created_at__gte=start).count()


def _compose(country, identifier, address, counts):
    entry = listing.lookup(country, identifier)
    name = entry[1].name if entry else ""
    with translation.override(settings.LANGUAGE_CODE):
        where = {"country": country, "number": identifier}
        page = base_url() + reverse("orgs:listed", kwargs=where)
        removal = base_url() + reverse("orgs:removal", kwargs=where)
        subject = settings.ACCOUNT_EMAIL_SUBJECT_PREFIX + _(
            "Volunteers can find %(name)s on Better Volunteer"
        ) % {"name": name}
        text = "\n\n".join(
            [
                _(
                    "Better Volunteer is a free site where volunteers find local volunteer days and keep a record of their hours, verified by location, a QR code or the organizer."
                ),
                _(
                    "%(name)s already has a page there, built from the public register, waiting to be claimed."
                )
                % {"name": name},
                demand.line_for(country, identifier, counts),
                _(
                    "To claim your page and post a first volunteer day, follow this link. We check the official register and review every claim before the page is handed over."
                ),
                page,
                _(
                    "This is the only email we send you, and you do not need to reply. If you would rather not have a page about %(name)s on Better Volunteer, ask for its removal here:"
                )
                % {"name": name},
                removal,
            ]
        )
    return EmailMessage(subject, text, settings.DEFAULT_FROM_EMAIL, [address])


def invite(country, identifier, counts=None):
    """Email one unclaimed nonprofit. Returns "sent", or why not: "off" (the switch), "other_country" (this deploy is another country's), "daily_cap", "claimed", "no_address", "already", "address_used", "over_ceiling" or "failed"."""
    if not supply.enabled():
        return "off"
    if settings.BV_COUNTRY and settings.BV_COUNTRY != country:
        return "other_country"
    if sent_today() >= supply.settings().invites_per_day:
        return "daily_cap"
    if listing.state(country, identifier)[0] != "unclaimed":
        return "claimed"
    address = queue.address_of(country, identifier)
    if not address:
        return "no_address"
    return queue.deliver(
        country,
        identifier,
        address,
        lambda: _compose(country, identifier, address, counts),
        "outreach",
    )


def run(metro_ids, limit=None, dry_run=False):
    """One pass over the shortlists of the named metros (ids of data/metros.json), best first. Returns a count per outcome. A dry run sends and writes nothing: "would_send" counts the nonprofits a real run would try."""
    outcome = Counter()
    if not dry_run and not supply.enabled():
        outcome["off"] += 1
        return outcome
    counts, tried = {}, 0
    for metro_id in metro_ids:
        metro = metros.get(metro_id)
        if metro is None or (settings.BV_COUNTRY and metro.country != settings.BV_COUNTRY):
            outcome["unknown_metro"] += 1
            continue
        counts.setdefault(metro.country, demand.followers(metro.country))
        for candidate in shortlist.shortlist(metro):
            if limit is not None and tried >= limit:
                return outcome
            if not candidate.has_address:
                outcome["no_address"] += 1
                continue
            tried += 1
            if dry_run:
                taken = NonprofitInvite.objects.filter(
                    country=candidate.country, identifier=candidate.identifier
                ).exists()
                outcome["already" if taken else "would_send"] += 1
                continue
            result = invite(candidate.country, candidate.identifier, counts[metro.country])
            outcome[result] += 1
            if result in ("daily_cap", "over_ceiling"):
                return outcome
    return outcome
