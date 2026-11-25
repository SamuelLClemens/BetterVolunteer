"""What the organization dashboard draws: the key figures, today's and later volunteer days, recent verified hours, causes, the month calendar and the business plan, read in a bounded number of queries."""

from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time, timedelta
from importlib import import_module

from django.apps import apps as django_apps
from django.db.models import Count, F
from django.urls import NoReverseMatch, reverse
from django.utils import timezone

from apps.events import causes as cause_names
from apps.events import monthgrid
from apps.events.models import EventCause
from apps.hours import services as hours
from apps.hours.models import HourEntry

TODAY_SHOWN = 3  # days happening today that are listed
LATER_SHOWN = 4  # later days that are listed before "and more"
VERIFIED_SHOWN = 5  # recently verified entries that are listed


@dataclass(frozen=True)
class MiniMonth:
    """The small month calendar: whole weeks of cells (monthgrid.Cell) and the page its dates lead to ("" for none)."""

    first: date
    headings: list
    weeks: list
    url: str


@dataclass(frozen=True)
class Dashboard:
    """Everything the dashboard draws for one organization; a nonprofit and a business fill different parts."""

    calendar: MiniMonth
    initials: str
    verified_hours: float = 0
    waiting: int = 0
    overdue: int = 0
    today: list = field(default_factory=list)
    later: list = field(default_factory=list)
    more_later: int = 0
    recent: list = field(default_factory=list)
    causes: list = field(default_factory=list)
    plan_name: str = ""  # "" when the business has no plan, or sponsorship plans are not built yet
    plans_url: str = ""  # "" until the plans page exists (slice D1)


def url_if_exists(name, **kwargs):
    """The address of a page, or "" when its slice has not built it yet (so no dead link is drawn)."""
    try:
        return reverse(name, kwargs=kwargs or None)
    except NoReverseMatch:
        return ""


def initials(name):
    """Up to two capital letters from a name (first letters of its first two words)."""
    return "".join(word[0] for word in str(name).split()[:2]).upper()


def sponsorship_plan(org):
    """The name of the business's sponsorship plan, or "" while apps.sponsors (D1) is absent or the business has none."""
    if not django_apps.is_installed("apps.sponsors"):
        return ""
    plan = import_module("apps.sponsors.services").plan_for(org)
    return str(getattr(plan, "name", plan)) if plan else ""


def _upcoming(org, now):
    """The organization's open days that have not ended, soonest first, each with its sign-up count (taken).

    events.services.MAX_UPCOMING_PER_ORG bounds how many an organization may have at once."""
    return list(
        org.events.filter(status="published", ends_at__gt=now)
        .annotate(taken=Count("signups"))
        .order_by("starts_at", "id")
    )


def _split(upcoming, now):
    """(today, later): a day is today's once it has started or when it starts today on its venue's clock."""
    today, later = [], []
    for day in upcoming:
        here = now.astimezone(day.tz).date()
        (today if day.local_start.date() <= here else later).append(day)
    return today, later


def _causes(org):
    """The names of the causes the organization's days serve, alphabetical (the Categories chips)."""
    slugs = (
        EventCause.objects.filter(event__org=org)
        .order_by()
        .values_list("cause", flat=True)
        .distinct()
    )
    return sorted(name for name in (str(cause_names.label(slug)) for slug in slugs) if name)


def sponsored_days(org, low, high):
    """The days a business sponsors in the window (BZ3), or none for a nonprofit or while apps.sponsors is absent."""
    if org.kind != "business" or not django_apps.is_installed("apps.sponsors"):
        return []
    return import_module("apps.sponsors.sponsored").days_of(org, low, high)


def month_calendar(org, today, link):
    """This month with a dot on each date the organization has a day; those dates lead to link (when there is one)."""
    month = (today.year, today.month)
    shown = monthgrid.weeks(month, market=org.country)
    start, end = shown[0][0], shown[-1][-1]
    low = datetime.combine(start, time.min, tzinfo=UTC) - timedelta(days=1)  # a venue's clock runs
    high = datetime.combine(end, time.min, tzinfo=UTC) + timedelta(days=2)  # up to a day off UTC
    found = {}
    for event in [
        *org.events.filter(starts_at__gte=low, starts_at__lt=high),
        *sponsored_days(org, low, high),
    ]:
        local = event.local_start.date()
        if start <= local <= end:
            found.setdefault(local, []).append(event)
    rows = monthgrid.grid(month, found, today, None, False, market=org.country)
    for row in rows:
        for cell in row:
            cell.url = link if cell.count and link else None
    return MiniMonth(date(*month, 1), monthgrid.headings(market=org.country), rows, link)


def build(org, now=None):
    """The dashboard of a nonprofit (hours, days, causes) or a business (plan and facts), plus the calendar."""
    now = now or timezone.now()
    nonprofit = org.kind == "nonprofit"
    days_url = reverse("events:manage", kwargs={"org": org.slug}) if nonprofit else ""
    common = {
        "calendar": month_calendar(org, timezone.localdate(), days_url),
        "initials": initials(org.name),
    }
    if not nonprofit:
        plans_url = url_if_exists("pages:plans")
        return Dashboard(**common, plan_name=sponsorship_plan(org), plans_url=plans_url)
    totals = hours.totals_for_org(org)
    today, later = _split(_upcoming(org, now), now)
    recent = HourEntry.objects.filter(org=org, status="verified").select_related("user")
    return Dashboard(
        **common,
        verified_hours=round((totals["verified"] or 0) / 60, 2),
        waiting=totals["waiting"],
        overdue=totals["overdue"],
        today=today[:TODAY_SHOWN],
        later=later[:LATER_SHOWN],
        more_later=max(len(today) - TODAY_SHOWN, 0) + max(len(later) - LATER_SHOWN, 0),
        recent=list(recent.order_by(F("decided_at").desc(), F("id").desc())[:VERIFIED_SHOWN]),
        causes=_causes(org),
    )
