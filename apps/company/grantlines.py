"""The volunteer grants on a nonprofit's hours report (slice BZ2; legal items 152 and 178): for each pledge, the business, what it pledges for one verified hour, and the hours and amount its counted colleagues' hours at this nonprofit add up to, only while at least 10 different colleagues stand behind them. A pledge with fewer people shows no line at all, so the report never tells the nonprofit that some company's colleague volunteered there. The business pays the nonprofit directly: the site moves no money."""

from dataclasses import dataclass
from decimal import Decimal

from django.db.models import F, Q
from django.utils.translation import gettext as _

from apps.bizpage.report import money
from apps.hours.models import HourEntry
from apps.hours.report import plain
from apps.measures import rules

from . import config
from .grants import MINOR_UNITS, rate_text
from .models import Grant


@dataclass(frozen=True)
class Line:
    business: object
    rate: str  # the pledge for one verified hour, as text
    people: int
    hours: str  # whole or one decimal
    amount: str  # as text, in the pledge's currency


def _hours(minutes):
    return f"{minutes / 60:.1f}".removesuffix(".0")


def _grants(nonprofit, first, last):
    return list(
        Grant.objects.filter(
            business__country=nonprofit.country,
            business__status="approved",
            started_on__lte=last,
        )
        .filter(Q(ended_on__isnull=True) | Q(ended_on__gte=first))
        .select_related("business")
    )


def lines(nonprofit, first, last):
    """The grant lines for the nonprofit's report from `first` to `last` (empty while the switch is off)."""
    if nonprofit.kind != "nonprofit" or not config.settings().grants_enabled:
        return []
    grants = _grants(nonprofit, first, last)
    if not grants:
        return []
    rows = list(
        HourEntry.objects.filter(
            status="verified",
            org=nonprofit,
            user__company_team__business__in=[grant.business_id for grant in grants],
            user__company_team__counting_since__isnull=False,
            worked_on__gte=F("user__company_team__counting_since"),
        )
        .filter(worked_on__gte=first, worked_on__lte=last)
        .order_by()
        .values_list("user__company_team__business", "user", "worked_on", "minutes")
    )
    found = []
    for grant in grants:
        low, high = max(first, grant.started_on), min(last, grant.ended_on or last)
        mine = [
            (who, minutes)
            for biz, who, day, minutes in rows
            if biz == grant.business_id and low <= day <= high
        ]
        people = {who for who, _minutes in mine}
        if rules.count(len(people)).state != "value":
            continue
        minutes = sum(minutes for _who, minutes in mine)
        amount = Decimal(grant.per_hour) * minutes / 60 / MINOR_UNITS
        found.append(
            Line(
                grant.business,
                rate_text(grant),
                len(people),
                _hours(minutes),
                money(amount, grant.currency),
            )
        )
    return sorted(found, key=lambda line: line.business.name.lower())


def csv_rows(found):
    """The same lines as rows to append to the hours CSV (a business name that could run as a formula is made plain)."""
    if not found:
        return []
    rows = [
        [],
        [_("Company volunteer grants"), "", "", "", ""],
        [
            _("Company"),
            _("Pledged for one verified hour"),
            _("Colleagues"),
            _("Hours"),
            _("Pledged amount"),
        ],
    ]
    rows += [
        [plain(line.business.name), plain(line.rate), line.people, line.hours, plain(line.amount)]
        for line in found
    ]
    return rows
