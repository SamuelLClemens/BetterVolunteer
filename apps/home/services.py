"""Member home rules and queries: the level and progress, today's and later volunteer days, the feed, the organisations the person runs and the month calendar, each read in a bounded number of queries."""

from dataclasses import dataclass
from datetime import date

from django.urls import NoReverseMatch, reverse
from django.utils import timezone

from apps.events import monthgrid
from apps.events import services as days
from apps.events.models import Event
from apps.hours import services as hours
from apps.levels import services as levels
from apps.orgs.services import invitations_for, memberships_of
from apps.social import services as social

from . import feed

TODAY_SHOWN = 3  # days happening today that are listed
NEXT_SHOWN = 2  # later days that are listed before "and more"


@dataclass(frozen=True)
class MiniMonth:
    """The small month calendar: whole weeks of cells (`monthgrid.Cell`) and where the full calendar is."""

    first: date
    headings: list
    weeks: list
    url: str  # the full calendar on this month, with "Mine" on


@dataclass(frozen=True)
class Home:
    """Everything the member home page draws, worked out for one person."""

    standing: levels.Standing
    membership: (
        levels.Membership
    )  # Active (8 verified hours in the last 365 days) or the time still to go
    verified_hours: float  # for the large number
    is_new: bool  # no hours of any kind and nothing joined: the page welcomes them instead
    today: list  # joined days that have started or start today on the venue's clock
    later: list  # the next joined days after today, NEXT_SHOWN at most
    more_later: int  # joined days after those
    feed: list
    organisations: list  # memberships in organisations the person runs or works in
    invites: list
    calendar: MiniMonth
    rewards_url: str  # "" until the rewards page exists (slice D2)
    community: social.Community  # the people-met switch and a few faces (slice C12)


def url_if_exists(name, **kwargs):
    """The address of a page, or "" when its slice has not built it yet (so no dead link is drawn)."""
    try:
        return reverse(name, kwargs=kwargs or None)
    except NoReverseMatch:
        return ""


def joined_days(user, now):
    """The open days this person joined that have not ended, soonest first.

    A person may hold at most `events.services.MAX_UPCOMING_SIGNUPS` of them, so no limit is needed here."""
    return list(
        Event.objects.filter(
            signups__user=user, status="published", org__status="approved", ends_at__gt=now
        )
        .select_related("org")
        .order_by("starts_at", "id")
    )


def split_today(joined, now):
    """(today, later): a day is today's once it has started or when it starts today on its venue's clock."""
    today, later = [], []
    for day in joined:
        here = now.astimezone(day.tz).date()
        (today if day.local_start.date() <= here else later).append(day)
    return today, later


def month_calendar(user, today):
    """This month with a dot on each date the person joined a day; those dates link to the full calendar's "Mine" view."""
    month = (today.year, today.month)
    market = (
        user.country or None
    )  # the week of the person's own country; none known: of their language
    shown = monthgrid.weeks(month, market=market)
    found = days.days_between(user, shown[0][0], shown[-1][-1], only_mine=True, with_causes=False)
    rows = monthgrid.grid(month, found, today, None, True, market=market)
    base = reverse("events:calendar")
    for row in rows:
        for cell in row:
            cell.url = (
                base + cell.url if cell.url and cell.count else None
            )  # the grid's links are relative to the calendar page
    link = base + monthgrid.query(month, mine=True)
    return MiniMonth(date(*month, 1), monthgrid.headings(market=market), rows, link)


def build(user, now=None, country=None):
    """The page for a signed-in person: seven reads however long their history is (the check-in panel and the log form add four more). `country` is the visitor's market: the open days suggested come from it only (M1); the person's own days are never narrowed."""
    now = now or timezone.now()
    totals = hours.totals_for_user(user, since=levels.window_start(timezone.localdate(now)))
    verified = totals["verified"] or 0
    joined = joined_days(user, now)
    today, later = split_today(joined, now)
    return Home(
        standing=levels.standing_for(verified),
        membership=levels.membership_for(totals["recent"]),
        verified_hours=round(verified / 60, 2),
        is_new=not (verified or totals["pending"] or joined),
        today=today[:TODAY_SHOWN],
        later=later[:NEXT_SHOWN],
        more_later=max(len(later) - NEXT_SHOWN, 0) + max(len(today) - TODAY_SHOWN, 0),
        feed=feed.build(user, now=now, country=country),
        organisations=list(memberships_of(user)),
        invites=list(invitations_for(user)),
        calendar=month_calendar(user, timezone.localdate()),
        rewards_url=url_if_exists("rewards:mine"),
        community=social.home_card(user),
    )
