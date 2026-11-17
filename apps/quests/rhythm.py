"""The monthly rhythm (GM1): "N months in a row", not a streak. A month counts when the member has a verified day in it. One missed month in a calendar year is a pause that keeps the chain; a second missed month in the same year ends it. The month still in progress is never a miss. Nothing here is daily or weekly, public, ranked or sent as a reminder."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Rhythm:
    months: int  # months of the chain that hold a verified day
    pauses: tuple  # (year, month) of each pause month the chain used, oldest first
    this_month: bool  # a verified day already this month
    pause_free: bool  # this calendar year's pause month is still unused


def _index(day):
    return day.year * 12 + day.month - 1


def build(days, today):
    """The rhythm of these days (`days.verified_days`) on `today`."""
    active = {_index(day.on) for day in days}
    now = _index(today)
    this_month = now in active
    if not active:
        return Rhythm(0, (), False, True)
    index, count, used = (now if this_month else now - 1), 0, {}
    while index >= min(active):
        if index in active:
            count += 1
        elif index // 12 in used:
            break  # a second missed month in one year ends the chain
        else:
            used[index // 12] = index
        index -= 1
    if not count:
        return Rhythm(0, (), this_month, True)
    pauses = tuple((i // 12, i % 12 + 1) for i in sorted(used.values()))
    return Rhythm(count, pauses, this_month, today.year not in used)
