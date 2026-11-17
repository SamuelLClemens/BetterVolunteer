"""One seasonal or skill quest as a member sees it: its words, its state and whether it is done."""

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class Quest:
    key: str
    label: str  # English from data/quests.json; translated when shown
    text: str
    done: bool
    state: str = "open"  # "open", or "soon" for a seasonal quest whose window has not begun
    starts: date | None = None
    ends: date | None = None
