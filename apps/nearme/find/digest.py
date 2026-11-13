"""The digest of saved searches (FD1): for each active search that is due, the opportunities posted since it was last checked that match it, sent as one notice through apps/notify (which emails it within the day's ceiling). Capped: one digest per search per day or week, at most `digests_per_day` to one member in 24 hours and `digest_items` listed. Safe to run more than once a day."""

from datetime import timedelta

from django.http import QueryDict
from django.utils import timezone

from apps.core import markets
from apps.nearme.models import SavedSearch
from apps.notify import kinds
from apps.notify import services as notices
from apps.notify.models import Notice

from . import config, filters, query

DUE = {"daily": timedelta(hours=20), "weekly": timedelta(days=6, hours=20)}


def _period(saved, now):
    """Names the day or week of a digest, so a second run in it sends nothing."""
    if saved.cadence == "weekly":
        year, week, _day = now.isocalendar()
        return f"{year}w{week}"
    return now.date().isoformat()


def _fresh(saved):
    """(how many, the first few titles) of opportunities posted after the last check that match the search."""
    find = filters.Find(QueryDict(saved.query), saved.country)
    scope = query.Scope(saved.country)
    rows = query.apply(query.base(saved.country), find, scope).filter(
        created_at__gt=saved.last_checked_at
    )
    total = rows.order_by().count()
    titles = list(
        query.order(rows, find).values_list("title", flat=True)[: config.settings().digest_items]
    )
    return total, titles


def send_due(now=None):
    """Send the digests that are due; returns how many were made."""
    now = now or timezone.now()
    made = 0
    due = SavedSearch.objects.filter(stopped_at__isnull=True).exclude(country__in=markets.others())
    for saved in due.select_related("user"):
        if saved.last_checked_at > now - DUE[saved.cadence]:
            continue
        user = saved.user
        if not user.is_active or not user.email:
            continue
        total, titles = _fresh(saved)
        if not total:
            SavedSearch.objects.filter(pk=saved.pk).update(last_checked_at=now)
            continue
        recent = Notice.objects.filter(
            user=user, kind=kinds.FIND_DIGEST, created_at__gt=now - timedelta(hours=24)
        ).count()
        if recent >= config.settings().digests_per_day:
            continue  # tomorrow: what is new stays new, because the check time did not move
        sent = notices.send(
            user.pk,
            kinds.FIND_DIGEST,
            key=f"find-{saved.pk}-{_period(saved, now)}",
            count=total,
            titles=titles,
            token=saved.token,
        )
        SavedSearch.objects.filter(pk=saved.pk).update(
            last_checked_at=now, last_sent_at=now if sent else saved.last_sent_at
        )
        made += 1 if sent else 0
    return made
