"""The founder's draft values for reviews and endorsements, read once from data/ratings.json (DRAFT): the ratings needed before an approval share is public, and the skills that can be endorsed."""

import json
from functools import cache
from pathlib import Path

from django.utils.translation import gettext

SOURCE = Path(__file__).resolve().parent.parent.parent / "data" / "ratings.json"


@cache
def _data():
    return json.loads(SOURCE.read_text(encoding="utf-8"))


def min_public_ratings():
    """Below this many coordinator ratings a nonprofit shows no approval share: the ratings stay private."""
    return _data()["min_public_ratings"]


def max_skills():
    return _data()["max_skills_per_endorsement"]


def skill_keys():
    return [item["key"] for item in _data()["skills"]]


def skill_choices():
    """(key, translated name) for every skill, in the file's order."""
    return [(item["key"], gettext(item["name"])) for item in _data()["skills"]]


def skill_name(key):
    """The translated name of a skill; a key that left the file shows as itself."""
    for item in _data()["skills"]:
        if item["key"] == key:
            return gettext(item["name"])
    return key
