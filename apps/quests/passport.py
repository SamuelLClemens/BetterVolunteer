"""The cause passport (GM1): one stamp per cause, earned by a verified day spent on a volunteer day of that cause; Explorer at five causes. Worked out from verified days each time and never stored, like the level; hours logged by hand carry no cause and earn no stamp."""

from dataclasses import dataclass
from datetime import date

from apps.events import causes as cause_list

from . import config


@dataclass(frozen=True)
class Stamp:
    slug: str
    label: str  # the cause, translated when shown
    first_on: date | None  # the first verified day of this cause, None until stamped
    days: int  # verified days of this cause
    followed: bool = False  # the member chose this cause

    @property
    def earned(self):
        return self.days > 0


@dataclass(frozen=True)
class Passport:
    stamps: tuple
    explorer_at: int

    @property
    def earned(self):
        return sum(1 for stamp in self.stamps if stamp.earned)

    @property
    def total(self):
        return len(self.stamps)

    @property
    def explorer(self):
        return self.earned >= self.explorer_at

    @property
    def to_explorer(self):
        return max(0, self.explorer_at - self.earned)


def build(days, followed=()):
    """The passport of these days (`days.verified_days(..., with_causes=True)`, in date order): one stamp for each cause on the list."""
    seen = {}
    for day in days:
        for slug in day.causes:
            first, count = seen.get(slug, (day.on, 0))
            seen[slug] = (first, count + 1)
    stamps = tuple(
        Stamp(slug, label, *seen.get(slug, (None, 0)), slug in followed)
        for slug, label in cause_list.choices()
    )
    return Passport(stamps, config.settings().explorer_at)
