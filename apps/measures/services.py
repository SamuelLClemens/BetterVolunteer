"""The rows of the staff measures page (ME1): for each country and each of its confirmed launch metros, every measure of section 13 as one cell that prints its figure, hides it under the floor, or says "Not measured". One country is one set of rows, and the page names each measure that no stored data holds."""

from dataclasses import dataclass

from django.conf import settings
from django.utils.translation import gettext_lazy

from apps.orgs import metros, supply

from . import catalogue, config, figures, rules, windows

NAMES = {"US": gettext_lazy("United States"), "IL": gettext_lazy("Israel")}
EMPTY = {"share": rules.Ratio(0, 0), "median": rules.Median(None, 0)}


@dataclass(frozen=True)
class Row:
    key: str  # the measure's key in catalogue.py
    label: str
    target: str
    basis: str
    cells: tuple


@dataclass(frozen=True)
class Group:
    title: str
    rows: tuple


@dataclass(frozen=True)
class Section:
    code: str
    name: str
    metros: tuple  # the metro names, in the order the owner confirmed them
    groups: tuple


def countries():
    """This deploy's countries: its own alone when it is one country's instance (BV_COUNTRY), else both."""
    return (settings.BV_COUNTRY,) if settings.BV_COUNTRY else ("US", "IL")


def confirmed_metros(country):
    """The metros the owner confirmed for one country (data/supply.json launch_metros), in that order."""
    ids = supply.settings().launch_metros.get(country, ())
    return tuple(metro for metro in (metros.get(i, country) for i in ids) if metro)


def _target(measure):
    value = config.target(measure.target_key) if measure.target_key else None
    if measure.target is None or value is None:
        return str(rules.NO_TARGET)
    shown = f"{value}%" if measure.percent else str(value)
    return str(measure.target).format(value=shown)


def _cell(measure, values, metro_id):
    if measure.kind == "absent":
        return rules.absent()
    value = values.get(measure.key, {}).get(metro_id, EMPTY.get(measure.kind, 0))
    if measure.kind == "hours":
        return rules.hours(value)
    if measure.kind == "count":
        return rules.count(value)
    if measure.kind == "share":
        return rules.share(value)
    return rules.median(value, under=config.target("pilot_verify_hours"))


def _row(measure, values, found, window_days):
    return Row(
        key=measure.key,
        label=str(measure.label).format(days=window_days),
        target=_target(measure),
        basis=str(measure.basis).format(days=window_days),
        cells=tuple(_cell(measure, values, metro.id) for metro in found),
    )


def _sections(win):
    sections = []
    for code in countries():
        name = str(NAMES.get(code, code))
        found = confirmed_metros(code)
        if not found:
            sections.append(Section(code, name, (), ()))
            continue
        values = figures.for_country(code, win)
        groups = tuple(
            Group(
                str(title),
                tuple(
                    _row(measure, values, found, win.ahead_days)
                    for measure in catalogue.MEASURES
                    if measure.group == key
                ),
            )
            for key, title in catalogue.GROUPS
        )
        sections.append(Section(code, name, tuple(metro.name for metro in found), groups))
    return tuple(sections)


def page():
    """What the page prints: the day of the count, one section per country, and the names of the measures no stored data holds."""
    win = windows.current()
    return {
        "as_of": win.today,
        "sections": _sections(win),
        "absent": tuple(
            str(measure.label) for measure in catalogue.MEASURES if measure.kind == "absent"
        ),
    }
