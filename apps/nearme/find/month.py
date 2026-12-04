"""The Month view of Find opportunities: the old calendar, with the Find filters (FD1). The grid, the day panel and the "Mine" switch are the calendar's own; the days come from the same database query as the list."""

import calendar
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from django.db.models import Count
from django.utils import timezone

from apps.core import markets
from apps.crews import holds
from apps.events import monthgrid, observances
from apps.events.models import Event, SignUp

from . import query


@dataclass
class Slim:
    """What a grid cell needs of a day (its title, whether it is cancelled and its local start): the grid of a busy month is drawn from these, not from full rows."""

    pk: int
    title: str
    cancelled: bool
    local_start: datetime

    @property
    def is_cancelled(self):
        return self.cancelled


def _rows(user, find, scope, start, end, mine):
    low = datetime.combine(start, time.min, tzinfo=UTC) - timedelta(days=1)
    high = datetime.combine(end, time.min, tzinfo=UTC) + timedelta(days=2)
    if mine:
        # the member's own sign-ups in this market only: the two sites share nothing (package D)
        rows = Event.objects.filter(
            country=find.market, pk__in=SignUp.objects.filter(user=user).values("event_id")
        )
    else:
        rows = query.apply(
            query.base(find.market, upcoming=False, cancelled=True),
            find,
            scope,
            skip=("from", "to"),
        )
    return rows.filter(starts_at__gte=low, starts_at__lt=high, ongoing=False)


def _days(user, find, scope, start, end, mine, chosen):
    """({local date: [slim days]} for start to end, the chosen date's full days). "Mine" is the member's own sign-ups in this market, whatever the filters."""
    rows = _rows(user, find, scope, start, end, mine)
    grouped, on_chosen = {}, []
    found = rows.order_by("starts_at", "id").values_list(
        "pk", "title", "status", "starts_at", "timezone"
    )
    for pk, title, status, begins, zone in found:
        local = begins.astimezone(ZoneInfo(zone))
        if start <= local.date() <= end:
            grouped.setdefault(local.date(), []).append(
                Slim(pk, title, status == "cancelled", local)
            )
            if local.date() == chosen:
                on_chosen.append(pk)
    full = holds.annotate_held(
        Event.objects.filter(pk__in=on_chosen)
        .select_related("org")
        .prefetch_related("causes")
        .annotate(taken=Count("signups"))
        .order_by("starts_at", "id")
    )
    return grouped, list(full)


NEAR_DAYS = 3  # "Days near this date" looks this many days either side of an observance


def _this_month(find, month, found, mine):
    """[(observance, address of the Find list near it or None)] for the month: the country's own observances only, and a link only when the rows already fetched hold open days of that market near it."""
    first, last = date(*month, 1), date(*month, calendar.monthrange(*month)[1])
    shown = []
    for item in observances.between(find.market, first, last):
        low = item.start - timedelta(days=NEAR_DAYS)
        high = item.end + timedelta(days=NEAR_DAYS)
        near = not mine and any(
            not slim.is_cancelled and slim.local_start >= timezone.now()
            for day, rows in found.items()
            if low <= day <= high
            for slim in rows
        )
        link = find.query(view=None, page=None, **{"from": low.isoformat(), "to": high.isoformat()})
        shown.append((item, link if near else None))
    return shown


def context(request, find, scope):
    """What the month template draws, or the address to go to when the month is outside the months the calendar opens."""
    today = markets.today(scope.market)
    month = monthgrid.parse_month(request.GET.get("month", ""))
    day = monthgrid.parse_day(request.GET.get("day", ""))
    if month is None:
        month = (day.year, day.month) if day else (today.year, today.month)
    mine = request.GET.get("mine") == "1" and request.user.is_authenticated
    fitted = monthgrid.clamp(month, today)
    extra = {"tab": "opportunities", "view": "month", **find.values()}
    if fitted != month:
        return None, monthgrid.query(fitted, None, mine, extra=extra)
    chosen = day if day and (day.year, day.month) == month else None
    first, last = monthgrid.allowed(today)
    links = {
        "previous": monthgrid.query(monthgrid.shift(month, -1), None, mine, extra=extra)
        if month > first
        else None,
        "next": monthgrid.query(monthgrid.shift(month, 1), None, mine, extra=extra)
        if month < last
        else None,
        "today": monthgrid.query((today.year, today.month), None, mine, extra=extra),
        "month_view": monthgrid.query(month, chosen, mine, extra=extra),
        "list_view": find.query(view=None),
        "all": monthgrid.query(month, chosen, False, extra=extra),
        "mine": monthgrid.query(month, chosen, True, extra=extra),
        "clear": find.without(*find.values()),
    }
    shown = monthgrid.weeks(month, market=find.market)
    found, on_chosen = _days(request.user, find, scope, shown[0][0], shown[-1][-1], mine, chosen)
    observed = observances.by_day(find.market, shown[0][0], shown[-1][-1])
    rows = monthgrid.grid(
        month, found, today, chosen, mine, extra=extra, market=find.market, observed=observed
    )
    return {
        "view": "month",
        "first": date(*month, 1),
        "only_mine": mine,
        "selected": chosen,
        "nav": links,
        "headings": monthgrid.headings(market=find.market),
        "weeks": rows,
        "month_count": sum(cell.count for row in rows for cell in row if cell.in_month),
        "selected_days": on_chosen,
        "mine_kept": mine,
        "observances": _this_month(find, month, found, mine),
        "feed_code": (find.market or "").lower(),
    }, None
