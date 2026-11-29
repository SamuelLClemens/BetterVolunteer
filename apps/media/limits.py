"""The founder's draft numbers for stored images, read once from data/media.json (DRAFT: founder to confirm)."""

import json
from dataclasses import dataclass
from functools import cache
from pathlib import Path

SOURCE = Path(__file__).resolve().parent.parent.parent / "data" / "media.json"


@dataclass(frozen=True)
class Limits:
    live_per_owner: int  # images a member keeps at once (removed ones do not count)
    uploads_per_day: (
        int  # images a member may send in 24 hours, removed ones included, of every kind
    )
    journal_live_per_owner: int = 200  # journal photos (JR1) a member keeps at once; they do not count toward `live_per_owner`


@cache
def limits():
    data = json.loads(SOURCE.read_text(encoding="utf-8"))
    return Limits(
        live_per_owner=data["live_per_owner"],
        uploads_per_day=data["uploads_per_day"],
        journal_live_per_owner=data.get("journal_live_per_owner", 200),
    )
