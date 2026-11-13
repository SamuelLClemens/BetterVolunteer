"""The Nonprofits and Perks tabs of Find (FD1): the near-me queries of N1 and N2, for the visitor's market only, with the place and interest filters of the page. The Jobs tab is a link to the jobs page and only carries the filters over."""

from django.utils.http import urlencode

from apps.events import causes as cause_names
from apps.nearme import kinds
from apps.nearme import search as lookup

from . import cards, query


def jobs_query(away):
    """The jobs page's own parameters (`cause`, `place`, `radius`) from the Find filters; a filter it lacks is dropped."""
    got = {name: value for name, value in away.items() if value}
    if got.get("cause"):
        got["cause"] = got["cause"][0]  # the jobs page takes one cause
    return "?" + urlencode(got) if got else ""


def _cause_counts(find):
    """{cause: nonprofits} in the market (inside the radius of a typed place): chosen by the nonprofit or served by an upcoming day."""
    out = {}
    for slug, _label in cause_names.choices():
        rows = lookup._base(find.market, [slug])
        if find.near_on:
            rows = rows.filter(query.box_circle(find.place, find.radius_km))
        out[slug] = rows.count()
    return out


def fill(find, context):
    """Put the results of the Nonprofits or Perks tab into the page's context."""
    place = find.place if not find.online else None
    radius = find.radius_km
    if find.tab == "perks":
        found = kinds.perks(find.market, place, radius)
    elif place:
        found = lookup.near(find.market, find.cause, place, radius)
    else:
        found = lookup.anywhere(find.market, find.cause)
    for card in found.cards:
        card.away = cards.distance_text(card.km, find.unit) if card.km is not None else ""
    context["result"] = found
    context["origin"] = place
    context["kept"] = [("tab", find.tab)]
    context["nearest"] = []
    if place and not found.cards and find.tab == "nonprofits":
        context["nearest"] = lookup.near(find.market, [], place, 1500, limit=3).cards
        for card in context["nearest"]:
            card.away = cards.distance_text(card.km, find.unit)
    if find.tab == "nonprofits":
        counts = _cause_counts(find)
        context["cause_facet"] = [
            (slug, label, counts.get(slug, 0)) for slug, label in cause_names.choices()
        ]
