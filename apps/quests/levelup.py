"""The level-up moment (GM1): the fruit level a member holds, the day a verified hour lifted them over the line and the perk that level unlocked. The member home shows it for `level_up_days` days; the level-up page shows it at any time. Worked out from verified hours; nothing is stored."""

from dataclasses import dataclass
from datetime import date

from django.utils import timezone

from apps.levels import ladder
from apps.rewards import catalog

from . import config


@dataclass(frozen=True)
class LevelUp:
    level: ladder.Level
    reached_on: date
    recent: bool  # reached within level_up_days
    tier: object  # the rewards.catalog.Tier this level unlocked, or None


def current(entries, today):
    """The level now held, from the rows of `days.rows` (oldest decision first), or None before the first fruit level."""
    total, held, reached_at = 0, 0, None
    for _day, minutes, _event, when in entries:
        total += minutes
        number = ladder.level_for(total).number
        if number > held:
            held, reached_at = number, when
    if not held:
        return None
    reached_on = timezone.localdate(reached_at)
    recent = 0 <= (today - reached_on).days <= config.settings().level_up_days
    tier = next((tier for tier in catalog.all_tiers() if tier.level.number == held), None)
    return LevelUp(ladder.get(held), reached_on, recent, tier)
