"""The nonprofit door (L8a): the registers a nonprofit can search, the name of the number each one uses (EIN or amuta number), and what a nonprofit that is waiting for staff is told (the target is data/nonprofit_door.json, DRAFT)."""

import json
import logging
from dataclasses import dataclass
from datetime import date, timedelta
from functools import cache
from pathlib import Path
from zoneinfo import ZoneInfo

from django.utils import timezone

from apps.core import markets

from .models import COUNTRIES
from .registry import listing

logger = logging.getLogger(__name__)
SOURCE = Path(__file__).resolve().parent.parent.parent / "data" / "nonprofit_door.json"
ZONES = {
    "IL": "Asia/Jerusalem",
    "US": "America/New_York",
}  # the day a registration counts from is the nonprofit's own


@dataclass(frozen=True)
class Place:
    """A country whose register is loaded, and what its number is called there."""

    code: str
    label: str
    number: str  # "EIN" or "amuta number" (translated): the words the form and the search use for this country


@dataclass(frozen=True)
class Waiting:
    """What a waiting nonprofit is told: when it registered, the day staff aim to have answered (None when no target is stated) and whether that day has passed."""

    registered: date
    target: date | None
    late: bool


@dataclass(frozen=True)
class Config:
    review_days: int
    weekend: dict


@cache
def config():
    """The draft target and weekends; a value that is not a plain number is an error, never a guess."""
    data = json.loads(SOURCE.read_text(encoding="utf-8"))
    days = data["review_target_working_days"]
    if not isinstance(days, int) or isinstance(days, bool) or not 0 <= days <= 10:
        raise ValueError("data/nonprofit_door.json: review_target_working_days must be 0 to 10")
    weekend = data["weekend"]
    for key in (*ZONES, "other"):
        days_off = weekend.get(key)
        if not isinstance(days_off, list) or not all(
            isinstance(n, int) and 0 <= n <= 6 for n in days_off
        ):
            raise ValueError(f"data/nonprofit_door.json: weekend.{key} must list weekdays 0 to 6")
        if len(set(days_off)) > 5:
            raise ValueError(f"data/nonprofit_door.json: weekend.{key} leaves no working days")
    return Config(days, weekend)


def places(request):
    """The visitor's market's register with the name of its number, or none when that register is not loaded (M1: never the other country's)."""
    names = {code: str(label) for code, label in COUNTRIES}
    market = markets.of(request)
    try:
        found = [
            Place(a.country, names.get(a.country, a.country), str(a.identifier_name))
            for a in listing.countries()
            if a.country == market
        ]
    except Exception:  # the search is a lead, never a reason for the page to fail
        logger.warning("The loaded registers could not be read", exc_info=True)
        return []
    return found


def working_days_after(start, days, weekend):
    """The date `days` working days after `start` (weekdays in `weekend` do not count)."""
    day = start
    while days:
        day += timedelta(days=1)
        if day.weekday() not in weekend:
            days -= 1
    return day


def waiting(org, today=None):
    """What the dashboard tells a nonprofit that registered and waits for a decision, or None once it is decided (or for a business)."""
    if org.kind != "nonprofit" or org.status != "pending":
        return None
    zone = ZoneInfo(ZONES.get(org.country, "UTC"))
    registered = org.created_at.astimezone(zone).date()
    today = today or timezone.now().astimezone(zone).date()
    settings = config()
    if not settings.review_days:
        return Waiting(registered, None, False)
    off = settings.weekend.get(org.country, settings.weekend["other"])
    target = working_days_after(registered, settings.review_days, off)
    return Waiting(registered, target, today > target)
