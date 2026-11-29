"""The calm list (SO2): recaps and news from connections and followed nonprofits, newest first, ending with "You are caught up". No ranking, no unread counts and no endless scroll: it holds what is newer than `calm_days` days and at most `calm_max_items` items, and when more exist the page says older items are not shown. What a connection shares is read through the one rule of who sees what (apps.audience), and nothing passes between an adult and a minor. Every source takes the visitor's market (M1)."""

from dataclasses import dataclass
from datetime import datetime, timedelta

from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _

from apps.audience import connections
from apps.audience import services as audience
from apps.audience.models import CONNECTIONS
from apps.events.models import Event
from apps.quests import minors

from . import access, config, follows
from .models import DayOutcome, Recap


@dataclass(frozen=True)
class Entry:
    """One line of the list: when, what kind, the words and where it leads."""

    when: datetime
    tag: str
    text: str
    url: str
    rank: int  # breaks a tie in time the same way every time


@dataclass(frozen=True)
class Page:
    entries: list
    capped: bool  # more items than the list holds were found: the page says so


def _own_recaps(user, market, since):
    rows = Recap.objects.filter(
        user=user, checked_out_at__gte=since, event__country=market
    ).select_related("event__org")
    return [
        Entry(
            row.checked_out_at,
            _("Your recap"),
            _("You volunteered with %(org)s: %(day)s.")
            % {"org": row.event.org.name, "day": row.event.title},
            reverse("belonging:recap", kwargs={"event": row.event_id}),
            row.pk,
        )
        for row in rows
    ]


def _connections_recaps(user, market, since):
    people = {person.pk: person for person in connections.connections_of(user)}
    if not people:
        return []
    rows = Recap.objects.filter(
        user_id__in=list(people),
        shared_with=CONNECTIONS,
        checked_out_at__gte=since,
        event__country=market,
    ).select_related("event__org")
    related = audience.relations(user, list(people))
    found = []
    for row in rows:
        owner = people[row.user_id]
        item = audience.Item(row.user_id, row.shared_with, minor=minors.is_minor(owner))
        if not audience.can_see(user, item, related.get(row.user_id, audience.NONE)):
            continue
        if not access.same_class(user, owner):
            continue
        found.append(
            Entry(
                row.checked_out_at,
                _("A connection's recap"),
                _("%(name)s volunteered with %(org)s: %(day)s.")
                % {
                    "name": owner.display_name or _("A connection"),
                    "org": row.event.org.name,
                    "day": row.event.title,
                },
                reverse("events:detail", kwargs={"pk": row.event_id}),
                row.pk,
            )
        )
    return found


def _outcomes(followed, market, since):
    rows = DayOutcome.objects.filter(
        event__org_id__in=followed, recorded_at__gte=since, event__country=market
    ).select_related("event__org")
    return [
        Entry(
            row.recorded_at,
            _("News"),
            _("The team at %(org)s reports: %(number)d %(what)s (%(day)s).")
            % {
                "org": row.event.org.name,
                "number": row.count,
                "what": row.what,
                "day": row.event.title,
            },
            reverse("events:detail", kwargs={"pk": row.event_id}),
            row.pk,
        )
        for row in rows
    ]


def _new_days(followed, market, since, now):
    rows = Event.objects.filter(
        org_id__in=followed,
        org__status="approved",
        status="published",
        ends_at__gt=now,
        created_at__gte=since,
        country=market,
    ).select_related("org")
    return [
        Entry(
            row.created_at,
            _("News"),
            _("%(org)s posted a volunteer day: %(day)s.") % {"org": row.org.name, "day": row.title},
            reverse("events:detail", kwargs={"pk": row.pk}),
            row.pk,
        )
        for row in rows
    ]


def build(user, market, now=None):
    """The member's list for the market: newest first, at most `calm_max_items`."""
    now = now or timezone.now()
    since = now - timedelta(days=config.calm_days())
    found = []
    if config.recaps_enabled():
        found += _own_recaps(user, market, since) + _connections_recaps(user, market, since)
    if access.may_follow(user):
        followed = follows.followed_ids(user)
        if followed:
            if config.recaps_enabled():
                found += _outcomes(followed, market, since)
            found += _new_days(followed, market, since, now)
    found.sort(key=lambda entry: (entry.when, entry.rank), reverse=True)
    limit = config.calm_max()
    return Page(found[:limit], len(found) > limit)
