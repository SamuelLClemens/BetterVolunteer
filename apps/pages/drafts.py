"""Hidden drafts of the About, Terms and Privacy pages (slice BV-L1). The wording is in data/drafts.json, drafted for the owner to edit and sign; the pages exist only while `enabled` there is true (it ships false), only in English, and are linked from nowhere."""

import json
from functools import cache
from pathlib import Path

DRAFTS = Path(__file__).resolve().parent.parent.parent / "data" / "drafts.json"
NAMES = ("about", "terms", "privacy")


@cache
def _data():
    return json.loads(DRAFTS.read_text(encoding="utf-8"))


def enabled():
    """True only while the owner has switched the drafts on."""
    return _data()["enabled"] is True


def page(name):
    """The draft page called name, or None when the switch is off or the name is unknown."""
    if not enabled() or name not in NAMES:
        return None
    return _data()["pages"][name]
