"""The founder's draft numbers and word lists for report and hide, read once from data/safety.json (DRAFT: founder to confirm)."""

import json
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from django.utils.translation import gettext

SOURCE = Path(__file__).resolve().parent.parent.parent / "data" / "safety.json"
NOTE_COLUMN = 300  # the longest note the database holds, whatever the file says


@dataclass(frozen=True)
class Settings:
    reports_per_day: int  # sends per member per UTC day, at most
    note_max_length: int  # characters in a reporter's or staff member's optional note
    reasons: dict  # code -> English label: why a profile or image is reported or hidden
    restore_reasons: dict  # code -> English label: why staff show an item again
    restrictions_enabled: bool  # E3b switch (OFF): whether a member's posting limit is enforced


@cache
def settings():
    data = json.loads(SOURCE.read_text(encoding="utf-8"))
    return Settings(
        reports_per_day=data["reports_per_day"],
        note_max_length=min(data["note_max_length"], NOTE_COLUMN),
        reasons={row["code"]: row["label"] for row in data["reasons"]},
        restore_reasons={row["code"]: row["label"] for row in data["restore_reasons"]},
        restrictions_enabled=bool(data.get("restrictions_enabled", False)),
    )


def label(code):
    """The words for a reason code in the active language; a code that left the list is shown as it is."""
    english = settings().reasons.get(code) or settings().restore_reasons.get(code)
    return gettext(english) if english else code


def reason_choices():
    """(code, words) pairs for a report form, in the founder's order."""
    return [(code, gettext(text)) for code, text in settings().reasons.items()]


def clean_note(text):
    """A note as stored: trimmed, plain text, no longer than the limit."""
    return (text or "").strip()[: settings().note_max_length]
