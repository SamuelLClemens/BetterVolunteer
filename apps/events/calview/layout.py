"""Turns the calendar's items into what each view draws, without any inline style: Week and Day become columns of half-hour rows (a start row, a span and a lane, each a CSS class), Month and the mini-month become cells, Agenda becomes dated groups."""

from dataclasses import dataclass, field
from datetime import date, time, timedelta

from apps.events import monthgrid

ROW = 30  # minutes in one grid row
CHIPS = 3  # items named in a Month cell on a wide screen, then "+N more"
LANES = 3  # items side by side in one column at most


@dataclass
class Placed:
    """A timed item put on the grid: its first row (1 is the top), the rows it spans and its lane."""

    item: object
    row: int
    span: int
    lane: int


@dataclass
class Column:
    day: date
    is_today: bool
    all_day: list
    timed: list = field(default_factory=list)
    lanes: int = 1
    number: int = 1  # the column's place in the grid, from 1
    url: str = ""  # the Day view of this date


@dataclass
class Grid:
    columns: list
    hours: list  # [(first row, time)] one label an hour
    rows: int


def _lanes(placed):
    """Give each item of one day the first lane that is free when it starts; return the number of lanes used."""
    ends = []
    for one in sorted(placed, key=lambda p: (p.item.start, p.item.end)):
        for index, end in enumerate(ends):
            if end <= one.item.start:
                ends[index], one.lane = one.item.end, index + 1
                break
        else:
            ends.append(one.item.end)
            one.lane = min(len(ends), LANES)
    return min(max(len(ends), 1), LANES)


def grid(days, grouped, today, link):
    """The Week or Day grid for these dates. The rows run from 08:00 (earlier when a day starts earlier) to 18:00 (later when one ends later)."""
    timed = [i for d in days for i in grouped.get(d, []) if not i.all_day]
    first = min([8] + [i.start // 60 for i in timed])
    last = min(24, max([18] + [-(-i.end // 60) for i in timed]))
    rows = (last - first) * 2
    columns = []
    for number, day in enumerate(days, 1):
        items = grouped.get(day, [])
        column = Column(
            day, day == today, [i for i in items if i.all_day], number=number, url=link(day)
        )
        for item in (i for i in items if not i.all_day):
            row = (item.start - first * 60) // ROW + 1
            span = max(1, -(-(item.end - item.start) // ROW))
            column.timed.append(Placed(item, row, min(span, rows - row + 1), 1))
        column.lanes = _lanes(column.timed)
        columns.append(column)
    hours = [((h - first) * 2 + 1, time(h % 24, 0)) for h in range(first, last)]
    return Grid(columns, hours, rows)


@dataclass
class Cell:
    day: date
    in_month: bool
    is_today: bool
    is_selected: bool
    count: int
    items: list
    more: int
    dots: list
    label: str = ""
    url: str = ""


def cells(month, grouped, today, selected, market, link):
    """The month as whole weeks of cells (the dates of the neighbouring months included)."""
    out = []
    for week in monthgrid.weeks(month, market=market):
        row = []
        for day in week:
            items = grouped.get(day, [])
            shown = [i for i in items if not i.cancelled]
            row.append(
                Cell(
                    day, (day.year, day.month) == month, day == today, day == selected,
                    sum(1 for i in shown if i.kind != "obs"), items[:CHIPS],
                    max(len(items) - CHIPS, 0), shown[:3],
                    monthgrid.label(day, sum(1 for i in shown if i.kind != "obs")), link(day),
                )
            )  # fmt: skip
        out.append(row)
    return out


@dataclass
class Mini:
    day: date
    in_month: bool
    is_today: bool
    is_anchor: bool
    count: int
    url: str


def mini(anchor, grouped, today, market, link):
    """The mini-month for the anchor's month: the weeks, each date with how many days it holds and the address of that date."""
    month = (anchor.year, anchor.month)
    return [
        [
            Mini(
                day, (day.year, day.month) == month, day == today, day == anchor,
                sum(1 for i in grouped.get(day, []) if i.kind != "obs" and not i.cancelled),
                link(day),
            )
            for day in week
        ]
        for week in monthgrid.weeks(month, market=market)
    ]  # fmt: skip


def agenda(start, end, grouped, link):
    """[(date, items, address of the Day view)] for each date from start to end that holds something."""
    return [(d, grouped[d], link(d)) for d in _days(start, end) if grouped.get(d)]


def _days(start, end):
    return [start + timedelta(days=n) for n in range((end - start).days + 1)]


def day_list(start, end):
    return _days(start, end)


def headings(market):
    """[(full name, short name)] of the weekdays in the order the week runs."""
    return monthgrid.headings(market=market)
