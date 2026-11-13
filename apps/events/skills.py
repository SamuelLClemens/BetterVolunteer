"""The skills a role may ask for and a member may declare, read once from data/skills.json (DRAFT: founder to confirm): eight groups, the same keys as the endorsement skills of data/ratings.json. Labels are translated when shown."""

import json
from functools import cache
from pathlib import Path

from django.utils.translation import gettext_lazy

SOURCE = Path(__file__).resolve().parent.parent.parent / "data" / "skills.json"


@cache
def _data():
    return json.loads(SOURCE.read_text(encoding="utf-8"))


def groups():
    """[(group key, translated group label, [(skill key, translated label)])] in the file's order."""
    return [
        (
            group["key"],
            gettext_lazy(group["label"]),
            [(item["key"], gettext_lazy(item["label"])) for item in group["skills"]],
        )
        for group in _data()["groups"]
    ]


def keys():
    return [item["key"] for group in _data()["groups"] for item in group["skills"]]


def choices():
    """(key, translated label) for every skill, flat, for a form field."""
    return [(key, label) for _group, _name, items in groups() for key, label in items]


def label(key):
    """The translated label of a skill; a key that left the file shows as itself."""
    return dict(choices()).get(key, key)


def valid(key):
    return key in keys()


def max_per_role():
    return _data()["max_skills_per_role"]


def alerts_per_day():
    return _data()["alerts_per_member_per_day"]


def checks_enabled():
    """True when the background-check and police-certificate requirement may be set and shown (legal items 105 and 106)."""
    return bool(_data()["checks_enabled"])
