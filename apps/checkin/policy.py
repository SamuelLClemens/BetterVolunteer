"""The founder's draft numbers for location evidence, read once from data/checkin.json (DRAFT: founder to confirm)."""

import json
from dataclasses import dataclass
from datetime import timedelta
from functools import cache
from pathlib import Path

SOURCE = Path(__file__).resolve().parent.parent.parent / "data" / "checkin.json"


@dataclass(frozen=True)
class Policy:
    every: timedelta  # how often the open day's page reads the position
    recover: timedelta  # how long after the last reading inside a missed check-out may end and still verify by rule
    outside_allowed: int  # readings outside the radius during a stay that still verify by rule
    retention: timedelta = timedelta(
        days=30
    )  # BV2-7: how long after a settled check-in its location results are kept (owner decision 2026-12-19: 30 days)

    @property
    def every_minutes(self):
        return int(self.every.total_seconds() // 60)


@cache
def policy():
    data = json.loads(SOURCE.read_text(encoding="utf-8"))
    return Policy(
        every=timedelta(minutes=data["reading_every_minutes"]),
        recover=timedelta(minutes=data["recover_within_minutes"]),
        outside_allowed=data["outside_readings_allowed"],
        retention=timedelta(days=data["location_retention_days"]),
    )
