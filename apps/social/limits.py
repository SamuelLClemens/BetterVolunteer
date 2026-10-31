"""The founder's draft numbers for the community page, read once from data/social.json (DRAFT: founder to confirm)."""

import json
from dataclasses import dataclass
from functools import cache
from pathlib import Path

SOURCE = Path(__file__).resolve().parent.parent.parent / "data" / "social.json"


@dataclass(frozen=True)
class Limits:
    window_days: int  # a shared day older than this makes no suggestion
    max_suggestions: int
    max_day_size: int  # a day with more verified volunteers than this makes no suggestion
    max_following: int


@cache
def limits():
    data = json.loads(SOURCE.read_text(encoding="utf-8"))
    return Limits(
        window_days=data["suggestion_window_days"],
        max_suggestions=data["max_suggestions"],
        max_day_size=data["max_day_size"],
        max_following=data["max_following"],
    )
