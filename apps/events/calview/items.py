"""One list for the calendar (CG1): the volunteer days posted here, the days listed elsewhere and the country's observances, each as an `Item` on the date and clock of its own venue. One country at a time (M1): every query takes the market."""

from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from django.utils.translation import gettext

from apps.events import causes, observances
from apps.events.models import Event, SignUp
from apps.external import services as external
from apps.nearme.find import query

MAX_POSTED = 800  # posted days read for one page
MAX_LISTED = 300  # days listed elsewhere read for one page
ALL_DAY_HOURS = 20  # a posted day this long or longer is drawn in the all-day row


@dataclass
class Item:
    """One thing on a date. `start` and `end` are minutes after midnight on the item's own date (None for the all-day row); an item that runs past midnight is cut there."""

    kind: str  # "day" (posted here), "listed" (listed elsewhere) or "obs" (an observance)
    title: str
    day: date
    start: int | None
    end: int | None
    url: str
    cause: str = ""
    cause_label: str = ""
    place: str = ""
    source: str = ""
    mine: bool = False
    cancelled: bool = False

    @property
    def all_day(self):
        return self.start is None

    @property
    def external(self):
        return self.kind != "day"

    @property
    def start_time(self):
        return None if self.start is None else time(self.start // 60, self.start % 60)

    @property
    def end_time(self):
        if self.end is None:
            return None
        if (
            self.end >= 1440
        ):  # ends at midnight, or is cut there: the clock reads 00:00, never 23:59
            return time(0, 0)
        return time(self.end // 60, self.end % 60)

    @property
    def sort(self):
        return (self.start is not None, self.start or 0, self.kind != "obs", self.title)


def _minutes(moment):
    return moment.hour * 60 + moment.minute


def _span(begin, finish):
    """(start, end) minutes on the begin's date, or (None, None) for the all-day row."""
    if finish - begin >= timedelta(hours=ALL_DAY_HOURS):
        return None, None
    end = 1440 if finish.date() > begin.date() else _minutes(finish)
    return _minutes(begin), max(end, _minutes(begin) + 15)


def _cause(event):
    for slug in event.cause_slugs:
        if causes.valid(slug):
            return slug, causes.label(slug)
    return "", ""


def mine_ids(user, market, low, high):
    """The ids of the days this member joined in this market (and only this market) in the window."""
    if not user.is_authenticated:
        return set()
    rows = SignUp.objects.filter(
        user=user, event__country=market, event__starts_at__gte=low, event__starts_at__lt=high
    )
    return set(rows.values_list("event_id", flat=True))


def _posted(params, user, scope, first, last, joined):
    low = datetime.combine(first, time.min, tzinfo=UTC) - timedelta(days=1)
    high = datetime.combine(last, time.min, tzinfo=UTC) + timedelta(days=2)
    if params.mine:
        rows = Event.objects.filter(country=params.market, pk__in=joined)
    else:
        rows = query.apply(
            query.base(params.market, upcoming=False, cancelled=True),
            params.find,
            scope,
            skip=("from", "to"),
        )
    rows = rows.filter(starts_at__gte=low, starts_at__lt=high, ongoing=False)
    rows = rows.select_related("org").prefetch_related("causes").order_by("starts_at", "id")
    found = []
    for event in rows[:MAX_POSTED]:
        begin = event.starts_at.astimezone(ZoneInfo(event.timezone))
        if not first <= begin.date() <= last:
            continue
        start, end = _span(begin, event.ends_at.astimezone(ZoneInfo(event.timezone)))
        slug, label = _cause(event)
        found.append(
            Item(
                "day", event.title, begin.date(), start, end, event.get_absolute_url(), slug, label,
                event.org.name, "", event.pk in joined, event.is_cancelled,
            )
        )  # fmt: skip
    return found


def _listed(market, first, last):
    found = []
    rows = external.listed(market).filter(local_date__range=(first, last))
    for day in rows[:MAX_LISTED]:
        start = end = None
        if not day.all_day:
            begin = day.starts_at.astimezone(ZoneInfo(day.timezone))
            start, end = _span(
                begin,
                (day.ends_at or day.starts_at + timedelta(hours=1)).astimezone(
                    ZoneInfo(day.timezone)
                ),
            )
        place = ", ".join(p for p in (day.place, day.city) if p)
        found.append(
            Item("listed", day.title, day.local_date, start, end, day.link, "", "", place, day.source.display_name)
        )  # fmt: skip
    return found


def _observed(market, first, last):
    found = []
    for day, rows in observances.by_day(market, first, last).items():
        for item in rows:
            found.append(
                Item("obs", item.title, day, None, None, item.link, "", gettext("Holiday or observance"))
            )  # fmt: skip
    return found


def load(params, user, scope, first, last):
    """{date: [items]} for the window, soonest first with the all-day row first. Days listed elsewhere and observances are left out while a filter narrows the days (they have no cause, place or time to match) and, under Mine, always."""
    joined = mine_ids(
        user,
        params.market,
        datetime.combine(first, time.min, tzinfo=UTC) - timedelta(days=1),
        datetime.combine(last, time.min, tzinfo=UTC) + timedelta(days=2),
    )
    found = _posted(params, user, scope, first, last, joined)
    if not params.mine:
        if not params.find.narrowing:
            found += _listed(params.market, first, last)
        found += _observed(params.market, first, last)
    grouped = {}
    for item in sorted(found, key=lambda one: one.sort):
        grouped.setdefault(item.day, []).append(item)
    return grouped


def counts(grouped):
    """{date: number of items that are not observances and not cancelled}."""
    return {
        day: sum(1 for i in rows if i.kind != "obs" and not i.cancelled)
        for day, rows in grouped.items()
    }
