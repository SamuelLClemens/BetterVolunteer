"""What the business page may say with numbers (slice L6a): the 5% pledge and two real counts, each shown only above the founder's draft floor in data/business_offer.json."""

import json
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from django.db import DatabaseError

from apps.levels import services as levels
from apps.orgs.models import Organization
from apps.rewards import catalog
from apps.waitlist import services as waitlist

SOURCE = Path(__file__).resolve().parent.parent.parent / "data" / "business_offer.json"


@dataclass(frozen=True)
class Floors:
    nonprofits_listed_from: int
    people_waiting_from: int


@cache
def floors():
    data = json.loads(SOURCE.read_text(encoding="utf-8"))
    found = Floors(**{name: data[name] for name in Floors.__dataclass_fields__})
    for name, value in vars(found).items():
        if not isinstance(value, int) or isinstance(value, bool) or value < 1:
            raise ValueError(
                f"data/business_offer.json: {name} must be a whole number of 1 or more"
            )
    return found


@dataclass(frozen=True)
class Counts:
    """Real numbers for a business reading the page. A count below its floor is None and the page leaves the line out."""

    nonprofits: int | None  # approved nonprofits
    people: int | None  # volunteers who confirmed their address on the waiting list

    @property
    def shown(self):
        return self.nonprofits is not None or self.people is not None


def above(number, floor):
    return number if number >= floor else None


def counts():
    """The two counts, read when the page is shown. Nothing is typed in by hand, and nothing below its floor is returned."""
    limit = floors()
    try:
        listed = Organization.objects.filter(kind="nonprofit", status="approved").count()
        return Counts(
            above(listed, limit.nonprofits_listed_from),
            above(waitlist.confirmed_count("member"), limit.people_waiting_from),
        )
    except DatabaseError:  # BV-MENU-FIX: the database is not answering; the page is still the offer, without its numbers
        return Counts(None, None)


def pledge_percent():
    """The 5% as one unit, from data/rewards.json (the pledge's own number, never repeated here)."""
    return catalog.base().discount_text


def terms():
    """What the offer card and the business page's headline need: the pledge percent and the numbers that define an Active member (from apps.levels, never typed here)."""
    return {
        "percent": pledge_percent(),
        "active_hours": levels.ACTIVE_HOURS,
        "active_days": levels.ACTIVE_WINDOW_DAYS,
    }
