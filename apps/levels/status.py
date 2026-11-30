"""Status timeline (S2): from a member's verified hours and data/status.json, when Active ends, when the fruit is safe until, when each step down falls. Pure functions: nothing is stored and nothing here sends."""

import json
from dataclasses import dataclass
from datetime import date, timedelta
from functools import cache
from pathlib import Path

from . import ladder

SOURCE = Path(__file__).resolve().parent.parent.parent / "data" / "status.json"


@dataclass(frozen=True)
class Config:
    enabled: bool
    active_minutes: int
    window_days: int
    apple_grace_months: int
    hold_years: int
    fade_years: int
    effective_from: date
    active_lead_days: int
    fade_leads_months: tuple
    stepdown_lead_days: int
    min_days_between: int


@cache
def config():
    data = json.loads(SOURCE.read_text(encoding="utf-8"))
    return Config(
        enabled=data["reminders_enabled"],
        active_minutes=data["active_hours"] * 60,
        window_days=data["active_window_days"],
        apple_grace_months=data["apple_grace_months"],
        hold_years=data["hold_years"],
        fade_years=data["fade_years"],
        effective_from=date.fromisoformat(data["effective_from"]),
        active_lead_days=data["active_lead_days"],
        fade_leads_months=tuple(data["fade_leads_months"]),
        stepdown_lead_days=data["stepdown_lead_days"],
        min_days_between=data["min_days_between"],
    )


def add_months(day, months):
    """The same day number `months` later (or earlier), or the month's last day when it has no such number."""
    index = day.year * 12 + day.month - 1 + months
    year, month = divmod(index, 12)
    month += 1
    for number in (day.day, 30, 29, 28):
        try:
            return date(year, month, number)
        except ValueError:
            continue
    raise AssertionError("unreachable")


@dataclass(frozen=True)
class Timeline:
    active_until: date  # the last day the member is Active
    active_end: date  # the first day they are not
    need_minutes: int  # verified minutes still to work to stay Active at active_end
    level: int  # the level the verified hours reach
    safe_until: date  # the day the fruit starts to go
    steps: tuple  # (date, level the member drops to) for each step down, in order


def active_until(hours, cfg=None):
    """The last day Active holds for these (worked_on, minutes) pairs, or None when the member never was Active.

    Going back from the newest day, the day where the running total first reaches the Active hours is the one whose
    window lasts longest; a day exactly `window_days` later still counts (G2)."""
    cfg = cfg or config()
    by_day = {}
    for worked_on, minutes in hours:
        by_day[worked_on] = by_day.get(worked_on, 0) + minutes
    total = 0
    for day in sorted(by_day, reverse=True):
        total += by_day[day]
        if total >= cfg.active_minutes:
            return day + timedelta(days=cfg.window_days)
    return None


def _steps(total_minutes, level, fade_start, fade_end):
    """Each step down in the fade: current hours are total * (1 - share of the fade gone), oldest first, so level L ends on
    the first day the current minutes are under its hours."""
    span = (fade_end - fade_start).days
    steps = []
    for number in range(level, 0, -1):
        needed = ladder.get(number).minutes
        gone = (
            1 - needed / total_minutes
        )  # share of the fade at which current hours fall below `needed`
        steps.append((fade_start + timedelta(days=int(gone * span) + 1), number - 1))
    return tuple(steps)


def timeline(hours, cfg=None):
    """The Timeline for a member's verified (worked_on, minutes) pairs, or None when they were never Active."""
    cfg = cfg or config()
    hours = list(hours)
    last = active_until(hours, cfg)
    if last is None:
        return None
    end = last + timedelta(days=1)
    total = sum(minutes for _, minutes in hours)
    level = ladder.level_for(total).number
    window_start = end - timedelta(days=cfg.window_days)
    recent = sum(minutes for day, minutes in hours if window_start <= day <= end)
    need = max(cfg.active_minutes - recent, 0)
    if level <= 1:  # Apple keeps it a short grace, then no fruit: one step
        safe = add_months(end, cfg.apple_grace_months)
        steps = ((safe, 0),)
    else:
        safe = add_months(end, 12 * cfg.hold_years)
        steps = _steps(total, level, safe, add_months(safe, 12 * cfg.fade_years))
    return Timeline(last, end, need, level, safe, steps)
