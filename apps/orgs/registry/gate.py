"""The switch for each further open list (L7): a list that needs its licence line and a legal answer loads nothing until `enabled` is true for it in data/registry_lists.json."""

import json
from functools import cache
from pathlib import Path

SOURCE = Path(__file__).resolve().parent.parent.parent.parent / "data" / "registry_lists.json"


@cache
def lists():
    """{list key: {"enabled": bool, "legal_item": int, ...}} read from data/registry_lists.json; a switch that is not a plain true or false is an error, never a guess."""
    found = json.loads(SOURCE.read_text(encoding="utf-8"))["lists"]
    for key, line in found.items():
        if not isinstance(line.get("enabled"), bool):
            raise ValueError(f"data/registry_lists.json: {key}: enabled must be true or false")
    return found


def is_on(key):
    """True only when the founder's file says so for this list; an unknown key is off."""
    return bool(lists().get(key, {}).get("enabled"))


def legal_item(key):
    """The number of the legal item in docs/PLAN.md that has to be answered before the list is switched on, or None."""
    return lists().get(key, {}).get("legal_item")
