"""The ten cause starters of the posting page (OP1), read once from `data/starters.json`: each fills the day form and its first role, and the person changes anything before posting."""

import json
from functools import cache
from pathlib import Path

from django.utils.translation import gettext

SOURCE = Path(__file__).resolve().parent / "data" / "starters.json"


@cache
def _read():
    return json.loads(SOURCE.read_text(encoding="utf-8"))["starters"]


def choices():
    """(key, translated name) for the starter menu."""
    return [(item["key"], gettext(item["label"])) for item in _read()]


def get(key):
    return next((item for item in _read() if item["key"] == key), None)


def initial(key):
    """(day fields, role fields) for the forms, in the active language; ({}, {}) for an unknown key."""
    item = get(key)
    if item is None:
        return {}, {}
    day = {
        "title": gettext(item["title"]["label"]),
        "description": gettext(item["about"]["label"]),
        "causes": item["causes"],
        "need": item["need"],
    }
    first = item["roles"][0]
    role = {
        "name": gettext(first["name"]),
        "spots": first["spots"],
        "skills_required": first["required"],
        "skills_nice": first["nice"],
        "min_age": first.get("min_age"),
    }
    return day, role


def extra_roles(key):
    """The other roles of a starter as role-field dicts, added after posting."""
    item = get(key)
    return [] if item is None else item["roles"][1:]
