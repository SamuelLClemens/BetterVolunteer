"""The metro report (slice SU1): per country and per launch metro, what supply and demand exist, so the owner can choose where to open first. Counts only: never a name, an address or a member's city; a count of people under the floor prints as "fewer than 10" and adds nothing to the score. One country at a time: every query is filtered by the country, and the two never share a row (docs/MASTER-PLAN.md section 6)."""

from collections import Counter
from dataclasses import dataclass, field, replace
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db.models import Q
from django.utils import timezone

from apps.core import launch
from apps.events.models import Event
from apps.orgs import metros, shortlist, supply
from apps.orgs.models import Organization

from .models import Entry

ELSEWHERE = "In no listed metro"


@dataclass(frozen=True)
class Row:
    """One metro (or, with `metro` None, the cities no listed metro holds) of one country."""

    country: str
    metro: object  # apps.orgs.metros.Metro or None
    approved: int  # approved nonprofits (their page is public)
    pending: int  # nonprofits whose claim waits for review
    enriched: int  # unclaimed nonprofits with an enriched page
    opportunities: int  # upcoming opportunities within the gate's window
    nonprofits: int  # distinct nonprofits behind those opportunities
    waiting: int = field(
        repr=False
    )  # confirmed waiting-list people: shown only through `waiting_text`
    members: int = field(repr=False)  # members who gave a city: shown only through `members_text`
    score: int = 0
    rank: int = 0  # 1 = best of its country; 0 for the row of no listed metro
    proposed: bool = False
    confirmed: bool = False  # the owner named it in data/supply.json launch_metros
    status: object = None  # launch.MetroStatus, None for the row of no listed metro

    @property
    def name(self):
        return self.metro.name if self.metro else ELSEWHERE

    @property
    def waiting_text(self):
        return supply.shown(self.waiting)

    @property
    def members_text(self):
        return supply.shown(self.members)


def countries():
    """The countries this deploy reports on: its own alone when it is one country's instance (CS1), else both, each on its own."""
    return (settings.BV_COUNTRY,) if settings.BV_COUNTRY else ("US", "IL")


def _by_metro(country, texts):
    """How many of the rows `texts` (a city text, or several fallbacks in order) fall in each metro id ("" for none)."""
    counts = Counter()
    for row in texts:
        row = (row,) if isinstance(row, str) else row
        counts[next((m for m in (metros.metro_id_of(country, t) for t in row) if m), "")] += 1
    return counts


def _opportunities(country):
    """metro id -> (opportunities, set of nonprofit ids), for the days and ongoing roles an approved nonprofit offers within the gate's window."""
    now = timezone.now()
    end = now + timedelta(days=launch.numbers().metro_window_days)
    rows = (
        Event.objects.filter(
            org__status="approved", status="published", country=country, ends_at__gt=now
        )
        .filter(Q(ongoing=True) | Q(starts_at__lte=end))
        .values_list("city", "org__city", "org__registry_claim__official_city", "org_id", "remote")
    )
    found = {}
    for city, org_city, claim_city, org_id, remote in rows:
        where = (
            ""
            if remote
            else (metros.metro_id_of(country, city) or _first(country, org_city, claim_city))
        )
        count, orgs = found.setdefault(where, (0, set()))
        orgs.add(org_id)
        found[where] = (count + 1, orgs)
    return found


def _first(country, *texts):
    return next((m for m in (metros.metro_id_of(country, t) for t in texts) if m), "")


def _build(country):
    s = supply.settings()
    nonprofits = Organization.objects.filter(kind="nonprofit", country=country)
    approved = _by_metro(
        country,
        nonprofits.filter(status="approved").values_list("city", "registry_claim__official_city"),
    )
    pending = _by_metro(
        country,
        nonprofits.filter(status="pending").values_list("city", "registry_claim__official_city"),
    )
    waiting = _by_metro(
        country,
        Entry.objects.filter(
            country=country, confirmed_at__isnull=False, joined_at__isnull=True
        ).values_list("city", flat=True),
    )
    members = _by_metro(
        country,
        get_user_model()
        .objects.filter(is_active=True, is_staff=False, country=country)
        .values_list("city", flat=True),
    )
    enriched, opportunities = shortlist.enriched_unclaimed(country), _opportunities(country)
    w = s.score_weights
    rows = []
    for metro in (*metros.for_country(country), None):
        key = metro.id if metro else ""
        opps, behind = opportunities.get(key, (0, set()))
        values = dict(
            approved=approved[key], pending=pending[key], enriched=enriched[key],
            opportunities=opps, nonprofits=len(behind), waiting=waiting[key], members=members[key],
        )  # fmt: skip
        score = (
            w["approved_nonprofits"] * values["approved"]
            + w["pending_nonprofits"] * values["pending"]
            + w["enriched_unclaimed"] * min(values["enriched"], s.enriched_cap)
            + w["waiting_list"] * supply.counted(values["waiting"])
            + w["members"] * supply.counted(values["members"])
            + w["opportunities"] * values["opportunities"]
        )
        rows.append(
            Row(
                country=country,
                metro=metro,
                score=score if metro else 0,
                confirmed=bool(metro and metro.id in s.launch_metros.get(country, ())),
                status=launch.metro_status(opps, len(behind)) if metro else None,
                **values,
            )  # fmt: skip
        )
    return rows


def report(country):
    """The rows of one country: its metros best score first (rank 1, 2, ...; the top `propose_per_market` with a score above 0 are proposed), then the row of no listed metro. Ties go to the metro's name, so a run is repeatable."""
    rows = _build(country)
    ranked = sorted((r for r in rows if r.metro), key=lambda r: (-r.score, r.metro.name))
    proposed = supply.settings().propose_per_market
    out = [
        replace(r, rank=i, proposed=i <= proposed and r.score > 0) for i, r in enumerate(ranked, 1)
    ]
    return out + [r for r in rows if not r.metro]


def gates():
    """For the waiting-list admin: per country, the metros the owner confirmed (else the proposed ones) with their gate, so the page says "ready" or "not yet" and why. Nothing here opens sign-up: that stays the owner's switch."""
    out = []
    for country in countries():
        rows = [r for r in report(country) if r.metro]
        chosen = [r for r in rows if r.confirmed] or [r for r in rows if r.proposed]
        out.append((country, bool(any(r.confirmed for r in rows)), chosen))
    return out
