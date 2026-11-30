"""The switches and the LinkedIn wording of the passport gaps (slice C10b), read once from data/profile_share.json (DRAFT; legal items 537, 539, 540 and 541). A file that cannot be read keeps every part off. No hour is ever given a money value (the owner's ruling of 2026-11-30; legal item 554), so the file holds no rate."""

import json
from functools import cache
from pathlib import Path

SOURCE = Path(__file__).resolve().parent.parent.parent / "data" / "profile_share.json"
DEFAULTS = {
    "card_enabled": False,
    "linkedin_enabled": False,
    "linkedin": {},
}


@cache
def _data():
    try:
        return {**DEFAULTS, **json.loads(SOURCE.read_text(encoding="utf-8"))}
    except (OSError, ValueError):
        return dict(DEFAULTS)


def card_enabled():
    """Switch (OFF, legal items 537 and 540): a public profile's link preview is the generated card."""
    return _data()["card_enabled"] is True


def linkedin_enabled():
    """Switch (OFF, legal item 539): the owner's page offers the Add to LinkedIn profile link."""
    return _data()["linkedin_enabled"] is True


def linkedin_words():
    """The fixed title and issuer name of the LinkedIn form: (certification name, organization name)."""
    entry = _data()["linkedin"]
    return (
        entry.get("certification_name") or "Better Volunteer service record",
        entry.get("organization_name") or "Better Volunteer",
    )
