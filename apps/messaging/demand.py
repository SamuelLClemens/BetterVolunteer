"""The demand line of an invitation (slice SU1): "N members near you follow <cause>", computed from real saved searches of real members, shown only when N reaches the floor (data/supply.json, DRAFT); under it, a neutral line. Only the count of people ever leaves this module, never who they are."""

from collections import defaultdict
from urllib.parse import parse_qs

from django.utils.translation import gettext as _
from django.utils.translation import ngettext

from apps.events import causes
from apps.nearme.models import SavedSearch
from apps.orgs import metros, supply
from apps.orgs.models import Enrichment, RegistryEntry


def followers(country):
    """(metro id, cause slug) -> how many distinct active members of this country, whose own city is in that metro, follow the cause through a saved search (the Find page's `cause` filter). A member counts once per cause."""
    people = defaultdict(set)
    rows = SavedSearch.objects.filter(
        country=country, stopped_at__isnull=True, user__is_active=True
    ).values_list("user_id", "query", "user__city")
    for user_id, query, city in rows:
        metro = metros.metro_id_of(country, city)
        if not metro:
            continue
        for cause in parse_qs(query).get("cause", ()):
            people[(metro, cause)].add(user_id)
    return {key: len(users) for key, users in people.items()}


def sentence(country, metro_id, cause, counts=None):
    """The line for one nonprofit: the count when at least the floor of members follow its cause near it, else a neutral line. `counts` is a prior `followers(country)` so a run asks the database once."""
    counts = followers(country) if counts is None else counts
    n = counts.get((metro_id, cause), 0) if metro_id and cause else 0
    label = causes.label(cause).lower()
    if n and n >= supply.person_floor() and label:
        return ngettext(
            "%(count)s member near you follows %(cause)s.",
            "%(count)s members near you follow %(cause)s.",
            n,
        ) % {"count": n, "cause": label}
    return _("Volunteers use it to find nonprofits near them that need help.")


def placing(country, identifier):
    """(metro id, cause slug) of one register entry: where its city sits and which cause its name and enriched mission name; ("", "") for what the data does not place."""
    entry = RegistryEntry.objects.filter(country=country, identifier=identifier).first()
    if entry is None:
        return "", ""
    page = Enrichment.objects.filter(country=country, identifier=identifier, hidden=False).first()
    mission, programs = (
        (page.mission, " ".join(map(str, page.programs or []))) if page else ("", "")
    )
    slugs = supply.causes_in(entry.name, entry.name_alt, mission, programs)
    return metros.metro_id_of(country, entry.city), (slugs[0] if slugs else "")


def line_for(country, identifier, counts=None):
    """The demand line (or the neutral one) for a register entry."""
    metro_id, cause = placing(country, identifier)
    return sentence(country, metro_id, cause, counts)
