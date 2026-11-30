"""The switches and numbers of talent search (slice TL1), read once from data/talent.json (DRAFT; legal items 147 and 148, owner items 430 to 433). A file that cannot be read keeps both switches off."""

import json
from functools import cache
from pathlib import Path

SOURCE = Path(__file__).resolve().parent.parent.parent / "data" / "talent.json"
DEFAULTS = {
    "employer_search_enabled": False,
    "nonprofit_search_enabled": False,
    "employer_messages_per_day": 10,
    "invitations_per_week": 3,
    "results_per_page": 20,
    "scan_limit": 500,
}
EMPLOYER, NONPROFIT = "employer", "nonprofit"


@cache
def _data():
    try:
        return {**DEFAULTS, **json.loads(SOURCE.read_text(encoding="utf-8"))}
    except (OSError, ValueError):
        return dict(DEFAULTS)


def employer_search_enabled():
    """Switch (OFF, legal item 147): Open to work, and approved businesses find and message the members who turned it on."""
    return _data()["employer_search_enabled"] is True


def nonprofit_search_enabled():
    """Switch (OFF, legal item 148): Open to nonprofit invitations, and approved nonprofits find and invite the members who turned it on."""
    return _data()["nonprofit_search_enabled"] is True


def enabled(side):
    """The switch of one side: EMPLOYER or NONPROFIT. Anything else is off."""
    if side == EMPLOYER:
        return employer_search_enabled()
    return side == NONPROFIT and nonprofit_search_enabled()


def any_enabled():
    return employer_search_enabled() or nonprofit_search_enabled()


def number(name):
    """One of the DRAFT numbers (a whole number of at least one)."""
    value = _data()[name]
    ok = isinstance(value, int) and not isinstance(value, bool) and value >= 1
    return value if ok else DEFAULTS[name]
