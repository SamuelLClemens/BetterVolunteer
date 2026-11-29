"""Who a member has volunteered beside: two verified hour entries on the same volunteer day, for people who both opted in and where neither hid the other. A card carries a name and a fruit level; no email, nonprofit, date or place is read into it."""

from dataclasses import dataclass
from datetime import timedelta

from django.db.models import Count, Max, Q, Sum
from django.utils import timezone
from django.utils.translation import gettext as _

from apps.accounts.models import User
from apps.hours.models import HourEntry
from apps.levels import services as levels
from apps.profiles import sections

from .limits import limits
from .models import Hidden, Preference


@dataclass(frozen=True)
class Person:
    """What one opted-in person lets the people they met see."""

    pk: int  # for the code that draws the page; never put in a page
    code: str  # in the address of their follow and hide buttons
    name: str
    initials: str
    level: object  # a levels.ladder.Level
    profile_handle: str  # "" unless the viewer may open that person's profile (PV1)


def is_discoverable(user):
    return Preference.objects.filter(user=user, discoverable=True).exists()


def hidden_ids(user):
    """Everyone this person hid and everyone who hid them: a hide works both ways, so neither sees the other."""
    pairs = Hidden.objects.filter(Q(user=user) | Q(other=user)).values_list("user_id", "other_id")
    return {pk for pair in pairs for pk in pair} - {user.pk}


def _shared(user, window):
    """Verified entries of other opted-in people on volunteer days `user` also worked and had verified, leaving out crowded days."""
    since = timezone.localdate() - timedelta(days=limits().window_days)
    mine = HourEntry.objects.filter(user=user, status="verified", event__isnull=False)
    if window:
        mine = mine.filter(worked_on__gte=since)
    days = mine.values("event_id")
    crowded = (
        HourEntry.objects.filter(status="verified", event_id__in=days)
        .values("event_id")
        .annotate(people=Count("user_id", distinct=True))
        .filter(people__gt=limits().max_day_size)
        .values("event_id")
    )
    rows = (
        HourEntry.objects.filter(
            status="verified",
            event_id__in=days,
            user__is_active=True,
            user__social_preference__discoverable=True,
        )
        .exclude(user=user)
        .exclude(event_id__in=crowded)
    )
    return rows.filter(worked_on__gte=since) if window else rows


def have_met(user, other, window=False):
    """Both opted in, neither hid the other, and they had hours verified on the same volunteer day (a crowded day does not count)."""
    return (
        is_discoverable(user)
        and other.pk not in hidden_ids(user)
        and _shared(user, window).filter(user=other).exists()
    )


def met_ids(user, window=True, limit=None):
    """Ids of the people met, most recent shared day first; nobody unless this person opted in."""
    if not is_discoverable(user):
        return []
    rows = _shared(user, window).exclude(user_id__in=hidden_ids(user))
    grouped = rows.values("user_id").annotate(last=Max("worked_on")).order_by("-last", "user_id")
    return [row["user_id"] for row in (grouped[:limit] if limit else grouped)]


def met_ids_on(user, event):
    """Ids of the people met on one volunteer day, by the same rule as `met_ids` (both opted in, neither hid the other, a crowded day counts for nothing); nobody unless this person opted in. The recap of a day (SO2) lists them."""
    if not is_discoverable(user):
        return []
    rows = _shared(user, False).filter(event_id=event.pk).exclude(user_id__in=hidden_ids(user))
    return sorted(set(rows.values_list("user_id", flat=True)))


def cards(ids, viewer=None):
    """Cards for these people in the order given, in a fixed number of queries: only active accounts that opted in are drawn, and a card links to a profile only when `viewer` may open it (one rule, apps.audience; no viewer reads as a visitor)."""
    ids = list(ids)
    if not ids:
        return []
    users = {
        user.pk: user
        for user in User.objects.filter(
            pk__in=ids, is_active=True, social_preference__discoverable=True
        ).select_related("social_preference")
    }
    minutes = dict(
        HourEntry.objects.filter(user_id__in=list(users), status="verified")
        .values("user_id")
        .annotate(total=Sum("minutes"))
        .values_list("user_id", "total")
    )
    handles = {pk: handle for pk, (handle, _keys) in sections.many(viewer, users).items()}
    people = []
    for pk in ids:
        user = users.get(pk)
        if user is None:
            continue
        name = user.display_name.strip()
        people.append(
            Person(
                pk=pk,
                code=user.social_preference.code,
                name=name or _("A Better Volunteer"),
                initials="".join(word[0] for word in name.split()[:2]).upper(),
                level=levels.standing_for(minutes.get(pk) or 0).level,
                profile_handle=handles.get(pk, ""),
            )
        )
    return people
