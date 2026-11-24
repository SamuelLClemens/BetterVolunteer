"""The founder's draft numbers for connections and their lists, read once from data/audience.json (DRAFT: founder to confirm)."""

import json
from dataclasses import dataclass
from functools import cache
from pathlib import Path

SOURCE = Path(__file__).resolve().parent.parent.parent / "data" / "audience.json"


@dataclass(frozen=True)
class Limits:
    asks_per_day: int  # requests to connect one member may send in 24 hours
    ask_again_days: int  # after an ending, the wait before the same two can ask again
    max_lists: int  # named lists one member may keep
    max_per_list: int  # people on one list


@cache
def limits():
    data = json.loads(SOURCE.read_text(encoding="utf-8"))
    return Limits(
        asks_per_day=data["asks_per_day"],
        ask_again_days=data["ask_again_days"],
        max_lists=data["max_lists"],
        max_per_list=data["max_per_list"],
    )
