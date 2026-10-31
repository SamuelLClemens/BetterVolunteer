"""Badges per contribution type in tiers, read once from data/badges.json (DRAFT). Only badges whose measure is built are awarded; a tier once earned is never lost because the measure is the best the member ever reached."""

import json
from dataclasses import dataclass
from datetime import timedelta
from functools import cache
from pathlib import Path

from django.utils.translation import gettext
from django.utils.translation import gettext_lazy as _

SOURCE = Path(__file__).resolve().parent.parent.parent / "data" / "badges.json"

# Names in data/badges.json, listed so scripts/i18n.py finds them (tests/test_badges.py keeps the two in step).
NAMES = (
    _("Regular"),
    _("First responder"),
    _("Mentor"),
    _("Connector"),
    _("Giver"),
    _("Reviewer"),
    _("Bronze"),
    _("Silver"),
    _("Gold"),
)


@dataclass(frozen=True)
class Tier:
    name: str  # English; translated when shown
    at: int  # the measure that earns it

    @property
    def label(self):
        return gettext(self.name)


@dataclass(frozen=True)
class Badge:
    slug: str
    name: str
    measure: str  # a key of MEASURES once it is built
    needs: str | None  # the slice that builds the measure, None when it exists
    tiers: tuple[Tier, ...]

    @property
    def label(self):
        return gettext(self.name)


@dataclass(frozen=True)
class Earned:
    """A badge a member has earned, at the highest tier their measure reaches."""

    badge: Badge
    tier: Tier
    value: int
    next_tier: Tier | None  # None at the top tier


def weeks_in_a_row(dates):
    """The longest run of calendar weeks (Monday to Sunday) that each hold at least one of these dates."""
    weeks = sorted({day - timedelta(days=day.weekday()) for day in dates})
    best = run = 0
    previous = None
    for week in weeks:
        run = run + 1 if previous is not None and week - previous == timedelta(days=7) else 1
        best, previous = max(best, run), week
    return best


# Every measure that can be worked out today, from the dates of a member's verified hours.
MEASURES = {"weeks_in_a_row": weeks_in_a_row}
# Measures another app supplies when the page is built: friends who joined through an invite link (apps/social).
FROM_OTHER_APPS = ("people_invited",)


def buildable(measure):
    """Whether a badge's measure can be worked out today."""
    return measure in MEASURES or measure in FROM_OTHER_APPS


@cache
def all_badges():
    data = json.loads(SOURCE.read_text(encoding="utf-8"))
    return tuple(
        Badge(
            item["slug"],
            item["name"],
            item["measure"],
            item["needs"],
            tuple(Tier(tier["name"], tier["at"]) for tier in item["tiers"]),
        )
        for item in data["badges"]
    )


def values_for(dates):
    """The built measures for a member, from the dates of their verified hours."""
    return {name: measure(dates) for name, measure in MEASURES.items()}


def earned(values):
    """The badges these measure values earn, each at its highest tier, in the file's order."""
    won = []
    for badge in all_badges():
        value = values.get(badge.measure)
        if value is None or not buildable(badge.measure):
            continue  # its measure is not built yet
        reached = [tier for tier in badge.tiers if value >= tier.at]
        if reached:
            above = [tier for tier in badge.tiers if value < tier.at]
            won.append(Earned(badge, reached[-1], value, above[0] if above else None))
    return won


def next_goal(values):
    """The nearest tier a member has not reached on a badge that can be earned today: (badge, tier, value), or None."""
    goals = []
    for badge in all_badges():
        value = values.get(badge.measure)
        if value is None or badge.measure not in MEASURES:
            continue
        above = [tier for tier in badge.tiers if value < tier.at]
        if above:
            goals.append((above[0].at - value, badge, above[0], value))
    if not goals:
        return None
    _gap, badge, tier, value = min(goals, key=lambda goal: goal[0])
    return badge, tier, value
