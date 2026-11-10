"""The Log hours page before a nonprofit is chosen (H1): one search over the nonprofits that joined and both registers, and the nonprofits this person logged with before."""

from django.db.models import Max

from apps.orgs.models import COUNTRIES, Organization
from apps.orgs.registry import listing

from . import services
from .models import HourEntry

RECENT = 5  # nonprofits offered as one tap before anything is typed


def recent(user, country=None):
    """The nonprofits (still taking hours) this person logged hours with, the latest first; with `country` (their market, M1) only that country's and the ones in no country of ours."""
    open_orgs = services.open_orgs()
    if country:
        open_orgs = open_orgs.filter(country__in=(country, "other"))
    last = (
        HourEntry.objects.filter(user=user, org__in=open_orgs)
        .values("org")
        .annotate(last=Max("worked_on"))
        .order_by("-last")[:RECENT]
    )
    ids = [row["org"] for row in last]
    found = Organization.objects.in_bulk(ids)
    return [found[pk] for pk in ids if pk in found]


def look(user, text, country=None):
    """What the page shows: results for the text, or the person's recent nonprofits when nothing was typed. Everything listed belongs to the visitor's country (their market, slice L5a, M1): the other country's register and nonprofits are not searched."""
    text = " ".join(str(text or "").split())
    short = bool(text) and len(text) < listing.MIN_CHARS
    context = {
        "q": text,
        "searched": bool(text),
        "too_short": short,
        "joined": [],
        "entries": [],
        "more": False,
        "slow": False,
        "recent": [] if text else recent(user, country),
    }
    if text and not short:
        joined, entries, more, slow = listing.find_all(text, country)
        names = dict(COUNTRIES)
        for entry in entries:
            entry.country_name = names.get(entry.country, entry.country)
        context.update(joined=joined, entries=entries, more=more, slow=slow)
    return context
