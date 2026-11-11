"""The founder's draft numbers for the waiting list, read once from data/waitlist.json (DRAFT: founder to confirm)."""

import json
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from apps.notify.limits import limits as notice_limits

SOURCE = Path(__file__).resolve().parent.parent.parent / "data" / "waitlist.json"


@dataclass(frozen=True)
class Settings:
    confirmations_per_day: int  # list emails in one UTC day, counted in the notice email day
    purge_unconfirmed_days: int  # an entry nobody confirmed is deleted after this long
    public_count_from: int  # the public count by door shows from this many confirmed entries
    consent_version: str  # stored with each entry; raised when the consent wording changes
    client_tries: int  # sends one browser may make in `client_window` seconds
    client_window: int
    address_tries: int  # sends for one address in `address_window` seconds
    address_window: int
    honeypot_weight: int  # a tripped honeypot counts as this many tries
    invite_expires_days: int  # L9: how long an invitation link works
    invite_batch_max: int  # L9: the most addresses one Invite-next-N run takes


@cache
def settings():
    data = json.loads(SOURCE.read_text(encoding="utf-8"))
    return Settings(**{name: data[name] for name in Settings.__dataclass_fields__})


def ceiling():
    """List emails allowed in a day: never above the notice ceiling, so the shared 100 a day on Resend Free holds."""
    return min(settings().confirmations_per_day, notice_limits().emails_per_day)
