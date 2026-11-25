"""The founder's draft values for reviews and endorsements, read once from data/ratings.json (DRAFT): the ratings needed before an approval share is public, the skills that can be endorsed, and for slice RT1 the switch, the categories and the red-flag reasons of a nonprofit's ratings of volunteers."""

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


# --- A nonprofit's ratings of volunteers and its red flags (slice RT1) -------------------------


def volunteer_ratings_enabled():
    """The one switch of RT1 (OFF): with it off there is no page, no write and no notice for volunteer ratings or red flags."""
    return _data().get("volunteer_ratings_enabled") is True


def flag_months():
    """A red flag disappears this many months after it was posted (DRAFT 24; item 194)."""
    return _data()["flag_months"]


def min_categories():
    """A rating needs at least this many of the categories."""
    return _data()["min_categories"]


def reply_max():
    return _data()["reply_max_chars"]


def decision_note_max():
    return _data()["decision_note_max_chars"]


def categories():
    """(key, translated name, translated one-line meaning) for every rating category, in the file's order."""
    return [
        (row["key"], gettext(row["name"]), gettext(row["about"]["label"]))
        for row in _data()["categories"]
    ]


def category_keys():
    return [row["key"] for row in _data()["categories"]]


def category_name(key):
    for row in _data()["categories"]:
        if row["key"] == key:
            return gettext(row["name"])
    return key


def legend():
    """(stars, short name, translated words) from 5 down to 1: what each star means."""
    return [
        (row["stars"], gettext(row["name"]), gettext(row["label"]))
        for row in _data()["rating_legend"]
    ]


def reason_keys():
    return [row["key"] for row in _data()["flag_reasons"]]


def reason_name(key):
    """The translated words of a flag reason; a key that left the file shows as itself."""
    for row in _data()["flag_reasons"]:
        if row["key"] == key:
            return gettext(row["name"])
    return key


def reason_groups():
    """[(tier name, [(key, reason words), ...]), ...] in the file's order: the groups of the reason list."""
    groups = []
    for tier in _data()["flag_tiers"]:
        found = [
            (row["key"], gettext(row["name"]))
            for row in _data()["flag_reasons"]
            if row["tier"] == tier["tier"]
        ]
        if found:
            groups.append((gettext(tier["name"]), found))
    return groups


def serious_line():
    """The sentence shown with the reason list about crimes and the police."""
    return gettext(_data()["serious_line"]["label"])
