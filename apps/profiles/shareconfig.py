"""The switches, the value-of-time rate and the LinkedIn wording of the passport gaps (slice C10b), read once from data/profile_share.json (DRAFT; legal items 537 to 541). A file that cannot be read keeps every part off."""

import json
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from functools import cache
from pathlib import Path

SOURCE = Path(__file__).resolve().parent.parent.parent / "data" / "profile_share.json"
DEFAULTS = {
    "card_enabled": False,
    "linkedin_enabled": False,
    "value_enabled": False,
    "value_of_time": {},
    "linkedin": {},
}
WORDS = ("symbol", "source", "label", "note", "preliminary_note")


@dataclass(frozen=True)
class Rate:
    """One market's published value of a volunteer hour and the words that go with it (all from the data file)."""

    amount: Decimal
    year: int
    preliminary: bool
    symbol: str
    source: str
    label: str
    note: str
    preliminary_note: str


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


def value_enabled():
    """Switch (OFF, legal item 538): the Contributions part shows an estimated value of the verified time."""
    return _data()["value_enabled"] is True


def rate_for(market):
    """The Rate of this market, or None when the data file has none or it is incomplete or not a positive finite number (no rate is ever invented)."""
    entry = _data()["value_of_time"].get(market)
    if not isinstance(entry, dict):
        return None
    try:
        amount = Decimal(str(entry["rate"]))
        year = entry["year"]
        words = [entry[key] for key in WORDS]
    except (KeyError, InvalidOperation, ValueError):
        return None
    if not (amount.is_finite() and amount > 0):
        return None
    if not isinstance(year, int) or isinstance(year, bool):
        return None
    if not all(isinstance(word, str) and word for word in words):
        return None
    return Rate(amount, year, entry.get("preliminary") is True, *words)


def linkedin_words():
    """The fixed title and issuer name of the LinkedIn form: (certification name, organization name)."""
    entry = _data()["linkedin"]
    return (
        entry.get("certification_name") or "Better Volunteer service record",
        entry.get("organization_name") or "Better Volunteer",
    )
