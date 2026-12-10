"""Age rules at sign-up (slice BVA-16), read once from data/age.json (DRAFT). With `teens_enabled` OFF (the default) only people aged 18 and over join; with it ON a person from `teen_min_age` to 17 may too. A file that cannot be read keeps the switch off. The date of birth is personal data: it is checked here and stored on the user, never logged, never put in an address and never drawn on a public page."""

import json
from functools import cache
from pathlib import Path

from allauth.core import context

from apps.core import markets

SOURCE = Path(__file__).resolve().parent.parent.parent / "data" / "age.json"
DEFAULTS = {"teens_enabled": False, "teen_min_age": 16}
ADULT_AGE = 18
OLDEST = 120  # a date further back than this is a typing mistake


@cache
def _data():
    try:
        return {**DEFAULTS, **json.loads(SOURCE.read_text(encoding="utf-8"))}
    except (OSError, ValueError):
        return dict(DEFAULTS)


def teens_enabled():
    """The switch (OFF): may a person aged 16 or 17 join? Never switched on by a build session."""
    return _data().get("teens_enabled") is True


def min_age():
    """The youngest age that may join now: 18 while the switch is OFF."""
    if not teens_enabled():
        return ADULT_AGE
    value = _data().get("teen_min_age")
    return value if isinstance(value, int) and 13 <= value < ADULT_AGE else DEFAULTS["teen_min_age"]


def today_here(request=None):
    """Today's date in the visitor's market (not UTC: an evening in the United States is already tomorrow there)."""
    request = request or context.request
    return markets.today(markets.of(request) if request else markets.DEFAULT_MARKET)


def age_on(born, today):
    """Whole years between `born` and `today` (a birthday counts from its own day; 29 February counts from 1 March in a common year)."""
    years = today.year - born.year
    return years - ((today.month, today.day) < (born.month, born.day))


def problem(born, today):
    """Why this date cannot join: "future", "implausible", "too_young", or None when it can."""
    if born > today:
        return "future"
    age = age_on(born, today)
    if age > OLDEST:
        return "implausible"
    if age < min_age():
        return "too_young"
    return None


def needs_tick(born, today):
    """The 18+ tick is asked of everyone who is 18 or over; a teen admitted by the switch cannot truthfully give it."""
    return age_on(born, today) >= ADULT_AGE


def is_minor(user, today=None):
    """True when the account holds a date of birth that makes the person under 18. Accounts with no date (all that came before) are adults by their own 18+ tick."""
    born = getattr(user, "birth_date", None)
    if born is None:
        return False
    today = today or markets.today(getattr(user, "country", "") or markets.DEFAULT_MARKET)
    return age_on(born, today) < ADULT_AGE
