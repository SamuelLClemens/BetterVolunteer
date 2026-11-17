"""Seasonal quests (GM1): a verified volunteer day inside a window taken from the member's country (a fixed date, a weekday rule, a holiday of the country's calendar or a national day of data/national-days.json). A quest shows while its window is open or opens within `show_ahead_days`; only verified days move it, each day capped."""

from datetime import date, timedelta

from apps.core import data

from . import config
from .quest import Quest


def _nth_weekday(year, month, weekday, n):
    """The n-th weekday (Monday 0) of a month."""
    first = date(year, month, 1)
    return first + timedelta(days=(weekday - first.weekday()) % 7 + 7 * (n - 1))


def anchors(rule, country, years):
    """The dates a window is built around: one a year for a rule, each listed date for a holiday or a national day."""
    kind = rule["kind"]
    if kind == "fixed":
        return [date(year, rule["month"], rule["day"]) for year in years]
    if kind == "nth_weekday":
        plus = timedelta(days=rule.get("plus_days", 0))
        return [
            _nth_weekday(year, rule["month"], rule["weekday"], rule["n"]) + plus for year in years
        ]
    if kind == "holiday":
        names = set(rule["names"])
        listed = data.load("holidays", country)["days"]
        return [date.fromisoformat(day["date"]) for day in listed if day["en"] in names]
    if kind == "national_day":
        listed = data.load("national-days", "")["days"]
        return [
            date.fromisoformat(day["date"])
            for day in listed
            if day["id"].startswith(rule["id_prefix"]) and country in day["markets"]
        ]
    raise ValueError(f"unknown window kind {kind}")


def window(item, country, today):
    """(start, end, state) of the window to show for one quest, or None: the one that holds today, else the next that opens soon."""
    rule = item["window"]
    before, after = (
        timedelta(days=rule.get("before_days", 0)),
        timedelta(days=rule.get("after_days", 0)),
    )
    years = (today.year - 1, today.year, today.year + 1)
    spans = sorted((anchor - before, anchor + after) for anchor in anchors(rule, country, years))
    for start, end in spans:
        if start <= today <= end:
            return start, end, "open"
    ahead = timedelta(days=config.settings().show_ahead_days)
    for start, end in spans:
        if today < start <= today + ahead:
            return start, end, "soon"
    return None


def seasonal(days, country, today):
    """The seasonal quests of this country that show today, done or not. `days` are `days.verified_days(..., with_causes=True)`."""
    shown = []
    for item in config.settings().seasonal:
        if country not in item["countries"]:
            continue
        try:
            found = window(item, country, today)
        except (OSError, KeyError, TypeError, ValueError):
            continue  # a broken rule hides its own quest and nothing else
        if found is None:
            continue
        start, end, state = found
        cause, need = item.get("cause", ""), item.get("min_minutes", 1)
        done = any(start <= day.on <= end and day.minutes_for(cause) >= need for day in days)
        shown.append(
            Quest(item["id"], item["label"], item["text"]["label"], done, state, start, end)
        )
    return tuple(shown)
