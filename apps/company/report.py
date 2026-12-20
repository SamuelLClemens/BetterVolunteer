"""What a business's team may read about its colleagues' volunteering (slice BZ2; legal items 90 and 175). The one place the floor is applied: a figure that rests on fewer than 10 people prints "Fewer than 10" instead (the floor and its words are `apps/measures/rules.py`, fixed in code so no data file can lower it). No name, no hour of one person and no total of hidden parts is ever printed."""

from dataclasses import dataclass
from datetime import date

from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _
from django.utils.translation import ngettext

from apps.bizpage.report import Row, money, shown
from apps.core.datewords import wdate_format
from apps.measures import rules

from . import counts


@dataclass(frozen=True)
class Report:
    since: date
    until: date
    days: int
    groups: tuple  # (title, rows) for the page and the CSV

    @property
    def start_text(self):
        """The first day as the active language writes it, isolated so a right-to-left page keeps it in one piece."""
        return format_html("<bdi>{}</bdi>", wdate_format(self.since, "j F Y"))


def _hours(minutes):
    return f"{minutes // 60}"


def _colleagues(n):
    return (
        Row(_("Colleagues on the team"), rules.count(n.joined)),
        Row(_("Colleagues whose hours count"), rules.count(n.counting)),
        Row(_("Colleagues who volunteered"), rules.count(n.people)),
    )


def _volunteering(n):
    rows = [
        Row(_("Verified hours"), shown(n.people, _hours(n.minutes))),
        Row(_("Nonprofits helped"), shown(n.people, str(n.nonprofits))),
        Row(_("Colleagues at team days"), rules.count(n.team_day_people)),
    ]
    if n.currency:
        rows.append(
            Row(_("Volunteer grant pledged"), shown(n.people, money(n.pledged, n.currency)))
        )
    return tuple(rows)


def _time_off(n):
    if not n.vto_hours:
        return ()
    used = round(100 * n.vto_minutes / (n.counting * n.vto_hours * 60)) if n.counting else 0
    return (
        Row(_("Paid volunteer hours offered each year"), rules.Cell(str(n.vto_hours), "value")),
        Row(_("Share of them used this year"), shown(n.counting, f"{used}%")),
    )


def goal_rows(goals):
    """One row for each challenge: its goal and the hours counted so far, hidden under the floor."""
    return tuple(
        Row(
            ngettext(
                "%(name)s: goal %(goal)d hour", "%(name)s: goal %(goal)d hours", goal.goal_hours
            )
            % {"name": goal.name, "goal": goal.goal_hours},
            shown(goal.people, _("%(hours)s hours") % {"hours": _hours(goal.minutes)}),
        )
        for goal in goals
    )


def build(n):
    """The report for the numbers `n` (`counts.Numbers`): every cell already under the floor rule."""
    groups = [
        (_("Colleagues"), _colleagues(n)),
        (_("Volunteering"), _volunteering(n)),
        (_("Paid volunteer time"), _time_off(n)),
        (_("Team challenges"), goal_rows(n.goals)),
    ]
    return Report(n.since, n.until, n.days, tuple((title, rows) for title, rows in groups if rows))


def of(business, now=None):
    """The report of one business over its window."""
    return build(counts.collect(business, now))


def public(n):
    """What anyone may read on the business page: how many colleagues volunteered and for how many hours, or None while fewer than 10 people stand behind it (item 176)."""
    if rules.count(n.people).state != "value":
        return None
    return {
        "people": n.people,
        "hours": n.minutes // 60,
        "nonprofits": n.nonprofits,
        "days": n.days,
    }
