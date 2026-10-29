"""The thermometer: how far a member is from the next fruit, as whole hours and a percentage (the strict CSP allows no inline styles, so both the compact bar and the profile's wide bar are native <progress> elements)."""

from dataclasses import dataclass
from math import ceil


@dataclass(frozen=True)
class Thermometer:
    """A member's distance to the next fruit; `next_number` is None at the top level."""

    level: int  # the level reached; 0 is a Better Volunteer with no fruit yet
    next_number: int | None
    next_fruit: str  # translated; "" at the top
    next_emoji: str
    hours_to_next: int  # whole hours, rounded up so "0 h" never shows while hours remain
    percent: int  # of the way from the level reached to the next one

    @property
    def at_top(self):
        return self.next_number is None

    @property
    def colour_level(self):
        """The level whose colour fills the thermometer: the fruit being climbed towards, or the top one."""
        return self.next_number or self.level


def build(standing):
    """The thermometer for a `levels.services.Standing`."""
    upcoming = standing.next_level
    return Thermometer(
        level=standing.level.number,
        next_number=upcoming.number if upcoming else None,
        next_fruit=upcoming.fruit_name if upcoming else "",
        next_emoji=upcoming.emoji if upcoming else "",
        hours_to_next=ceil(standing.minutes_to_next / 60) if upcoming else 0,
        percent=standing.percent,
    )
