"""The Month view of Find opportunities: the old calendar, with the Find filters (FD1). The grid, the day panel and the "Mine" switch are the calendar's own; the days come from the same database query as the list."""

from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from django.db.models import Count
from django.utils import timezone

from apps.crews import holds
from apps.events import monthgrid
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
        rows = Event.objects.filter(pk__in=SignUp.objects.filter(user=user).values("event_id"))
    else:
        rows = query.apply(
            query.base(find.market, upcoming=False, cancelled=True),
            find,
            scope,
            skip=("from", "to"),
        )
    return rows.filter(starts_at__gte=low, starts_at__lt=high, ongoing=False)


def _days(user, find, scope, start, end, mine, chosen):
    """({local date: [slim days]} for start to end, the chosen date's full days). "Mine" is the member's own sign-ups, whatever the country and filters."""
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


def context(request, find, scope):
    """What the month template draws, or the address to go to when the month is outside the months the calendar opens."""
    today = timezone.localdate()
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
    rows = monthgrid.grid(month, found, today, chosen, mine, extra=extra, market=find.market)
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
    }, None
