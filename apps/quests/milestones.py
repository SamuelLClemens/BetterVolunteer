"""Milestones between level 5 and level 10 (V1): at 4 verified hours a month level 5 comes in month 20 and level 10 in month 95, so smaller goals fill the road. An hours milestone sits strictly between two level thresholds; a months milestone counts the different calendar months with a verified day. Worked out from `days.rows` (verified hours only, uncapped like the level); nothing is stored."""

import logging
from dataclasses import dataclass
from datetime import date

from django.utils import timezone

from apps.levels import ladder

from . import config

logger = logging.getLogger(__name__)
FROM_LEVEL, UNTIL_LEVEL = 5, 10  # shown while the member holds level 5 to 9
KINDS = ("hours", "months")


@dataclass(frozen=True)
class Milestone:
    key: str
    kind: str  # "hours" or "months"
    at: int  # verified hours, or months with a verified day
    pose: str  # a pose of the guide character
    label: str  # English; translated when shown
    text: str


@dataclass(frozen=True)
class Reached:
    milestone: Milestone
    reached_on: date
    recent: bool  # reached within level_up_days


@dataclass(frozen=True)
class Road:
    """Where a member holding level 5 to 9 stands between the two levels."""

    reached: tuple  # Reached, in the order they were crossed
    next_hours: object  # the next hours Milestone, or None
    next_months: object  # the next months Milestone, or None
    hours: int  # whole verified hours so far
    months: int  # different months with a verified day

    @property
    def latest(self):
        return self.reached[-1] if self.reached else None

    @property
    def celebrating(self):
        """The milestone just crossed while it is recent, else None."""
        latest = self.latest
        return latest if latest and latest.recent else None


def _band():
    low, high = ladder.get(FROM_LEVEL), ladder.get(UNTIL_LEVEL)
    return (low.minutes, high.minutes) if low and high else None


def _milestone(item, band):
    """One entry of data/quests.json, or None (logged) when it is broken; a broken one hides only itself."""
    try:
        found = Milestone(
            str(item["id"]),
            item["kind"],
            item["at"],
            str(item["pose"]),
            str(item["label"]),
            str(item["text"]["label"]),
        )
    except (KeyError, TypeError):
        found = None
    ok = (
        found is not None
        and found.kind in KINDS
        and isinstance(found.at, int)
        and not isinstance(found.at, bool)
        and found.at >= 1
        and bool(found.label)
    )
    if ok and found.kind == "hours":
        thresholds = {level.minutes for level in ladder.all_levels()}
        minutes = found.at * 60
        ok = band[0] < minutes < band[1] and minutes not in thresholds
    if not ok:
        logger.warning("data/quests.json: milestone %r is broken and stays hidden", item.get("id"))
        return None
    return found


def defined():
    """The well-formed milestones of data/quests.json, hours ones first, each kind in order; a repeated id or mark counts once."""
    band = _band()
    if band is None:
        return ()
    found = [m for m in (_milestone(item, band) for item in config.settings().milestones) if m]
    seen, unique = set(), []
    for milestone in sorted(found, key=lambda m: (KINDS.index(m.kind), m.at)):
        if milestone.key not in seen and (milestone.kind, milestone.at) not in seen:
            seen |= {milestone.key, (milestone.kind, milestone.at)}
            unique.append(milestone)
    return tuple(unique)


def _need(milestone):
    return milestone.at * 60 if milestone.kind == "hours" else milestone.at


def road(entries, today):
    """The road of a member from the rows of `days.rows` (oldest decision first), or None unless they hold level 5 to 9. A milestone counts on the verified hour that crosses it while the member is inside the band; its day is that hour's decision day."""
    band = _band()
    if band is None:
        return None
    total, months, crossed = 0, set(), []
    waiting = list(defined())
    for day, minutes, _event, when in entries:
        total += minutes
        months.add((day.year, day.month))
        if not band[0] <= total < band[1]:
            continue
        for milestone in [
            m for m in waiting if (total if m.kind == "hours" else len(months)) >= _need(m)
        ]:
            waiting.remove(milestone)
            crossed.append((milestone, when))
    if not band[0] <= total < band[1]:
        return None
    window = config.settings().level_up_days
    reached = []
    for milestone, when in crossed:
        on = timezone.localdate(when)
        reached.append(Reached(milestone, on, 0 <= (today - on).days <= window))
    return Road(
        reached=tuple(reached),
        next_hours=next((m for m in waiting if m.kind == "hours"), None),
        next_months=next((m for m in waiting if m.kind == "months"), None),
        hours=total // 60,
        months=len(months),
    )
