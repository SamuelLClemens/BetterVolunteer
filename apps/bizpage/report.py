"""What a business's team may read of its growth numbers (slice BZ3; legal item 168, OFF). The one place the floor is applied: a figure that rests on fewer than 10 people prints "Fewer than 10" instead (the floor and its words are `apps/measures/rules.py`, fixed in code so no data file can lower it). No total is printed, so a hidden part can never be worked out from a shown whole; no balance is printed either, only what moved in the window."""

from dataclasses import dataclass
from datetime import date

from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _

from apps.benefits import wall
from apps.core.datewords import wdate_format
from apps.measures import rules

from . import growth

BENEFITS = (  # (ledger kind, label, whether members are behind it): units released are the business's own stock
    ("released", _("Units released to members"), False),
    ("reserved", _("Units held for members"), True),
    ("claimed", _("Units claimed"), True),
    ("redeemed", _("Units used"), True),
    ("donated", _("Units donated to the Community Pool"), True),
    ("returned", _("Units that came back unused after a member had them"), True),
)


@dataclass(frozen=True)
class Row:
    label: object  # lazy text
    cell: rules.Cell


@dataclass(frozen=True)
class Report:
    since: date
    until: date
    days: int
    customers: tuple
    money: tuple
    benefits: tuple

    @property
    def start_text(self):
        """The first day as the active language writes it, isolated so a right-to-left page keeps it in one piece."""
        return format_html("<bdi>{}</bdi>", wdate_format(self.since, "j F Y"))

    @property
    def groups(self):
        """(title, rows) for the page and the CSV."""
        return (
            (_("Volunteer-customers"), self.customers),
            (_("What the perks cost"), self.money),
            (_("Benefits you released"), self.benefits),
        )


def shown(people, text):
    """`text` when at least the floor of different people stand behind it, else the hidden cell."""
    if people >= rules.FLOOR:
        return rules.Cell(text, "value")
    return rules.Cell(rules.HIDDEN, "hidden")


def money(value, currency):
    """An amount as people write it ($6, $6.50, 0 for nothing)."""
    text = wall.money(value, currency)
    if text:
        return text
    return f"{wall.SYMBOLS[currency]}0" if currency in wall.SYMBOLS else f"0 {currency}"


def _customers(n):
    return (
        Row(_("New volunteer-customers"), rules.count(n.new)),
        Row(_("Returning volunteer-customers"), rules.count(n.returning)),
        Row(_("Repeat rate"), rules.share(rules.Ratio(n.repeat, n.people))),
        Row(_("Visits"), shown(n.people, str(n.visits))),
    )


def _money(n):
    names = (_("Perk cost"), _("Cost for each visit"))
    if not n.currency:  # no currency is known for this country, so no cost is worked out
        return tuple(Row(name, rules.absent()) for name in names)
    if n.costed_people < rules.FLOOR:
        return tuple(Row(name, shown(n.costed_people, "")) for name in names)
    return (
        Row(names[0], rules.Cell(money(n.cost, n.currency), "value")),
        Row(names[1], rules.Cell(money(n.cost / n.costed_visits, n.currency), "value")),
    )


def _benefits(n):
    rows = []
    for kind, label, with_members in BENEFITS:
        text = str(n.units[kind])
        rows.append(
            Row(label, shown(n.members[kind], text) if with_members else rules.Cell(text, "value"))
        )
    rows.append(Row(_("Members reached"), rules.count(n.reached)))
    return tuple(rows)


def build(n):
    """The report for the numbers `n` (`growth.Numbers`): every cell already under the floor rule."""
    return Report(
        since=n.since.date(),
        until=n.until.date(),
        days=n.days,
        customers=_customers(n),
        money=_money(n),
        benefits=_benefits(n),
    )


def of(business, days, now=None):
    """The report of one business over its last `days` days."""
    return build(growth.collect(business, days, now))
