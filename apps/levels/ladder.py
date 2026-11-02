"""The 20 fruit levels, read once from data/levels.json; fruits are translated when shown. Everyone who joins is a Better Volunteer (START, no fruit) until the first level's hours."""

import json
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from django.utils.translation import gettext

SOURCE = Path(__file__).resolve().parent.parent.parent / "data" / "levels.json"


@dataclass(frozen=True)
class Level:
    number: int  # 1 to 20; 0 is START, a Better Volunteer who has no fruit yet
    fruit: str  # English; "" for START
    emoji: str
    colour: str  # the custom property in static/levels/levels.css, for example --level-7
    hours: int  # cumulative verified hours that unlock it

    @property
    def minutes(self):
        return self.hours * 60

    @property
    def fruit_name(self):
        return gettext(self.fruit) if self.fruit else ""

    @property
    def display_name(self):
        """What the person is called: a Better Volunteer, and from level 1 which fruit level."""
        if not self.number:
            return gettext("Better Volunteer")
        return gettext("%(fruit)s level Better Volunteer") % {"fruit": self.fruit_name}


START = Level(0, "", "", "", 0)


@cache
def all_levels():
    """The 20 fruit levels in order, level 1 first (START is not among them)."""
    data = json.loads(SOURCE.read_text(encoding="utf-8"))
    return tuple(
        Level(item["number"], item["fruit"], item["emoji"], item["colour"], item["hours"])
        for item in data["levels"]
    )


def get(number):
    """The fruit level with this number (1 to 20), or None."""
    levels = all_levels()
    return levels[number - 1] if 1 <= number <= len(levels) else None


def level_for(minutes):
    """The highest level whose hours the verified minutes reach; below the first, START."""
    reached = START
    for level in all_levels():
        if minutes >= level.minutes:
            reached = level
    return reached
