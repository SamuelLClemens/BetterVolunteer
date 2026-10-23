"""The 30 levels, read once from data/levels.json; names and fruits are translated when shown."""

import json
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from django.utils.translation import gettext

SOURCE = Path(__file__).resolve().parent.parent.parent / "data" / "levels.json"


@dataclass(frozen=True)
class Level:
    number: int
    name: str  # English, as in the data file
    fruit: str  # English
    emoji: str
    colour: str  # the custom property in static/levels/levels.css, for example --level-7
    hours: int  # cumulative verified hours that unlock it

    @property
    def minutes(self):
        return self.hours * 60

    @property
    def display_name(self):
        return gettext(self.name)

    @property
    def fruit_name(self):
        return gettext(self.fruit)


@cache
def all_levels():
    """Every level in order, level 1 first."""
    data = json.loads(SOURCE.read_text(encoding="utf-8"))
    return tuple(
        Level(
            item["number"],
            item["name"],
            item["fruit"],
            item["emoji"],
            item["colour"],
            item["hours"],
        )
        for item in data["levels"]
    )


def get(number):
    """The level with this number, or None."""
    levels = all_levels()
    return levels[number - 1] if 1 <= number <= len(levels) else None


def level_for(minutes):
    """The highest level whose hours the verified minutes reach (everyone is at least level 1)."""
    reached = all_levels()[0]
    for level in all_levels():
        if minutes >= level.minutes:
            reached = level
    return reached
