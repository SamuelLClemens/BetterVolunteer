"""Who signed up for a nonprofit's days and who came, counted from that nonprofit's own records only (NP2): another nonprofit's days never enter a count, and nothing here is shown to the volunteer."""

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime
from zoneinfo import ZoneInfo

from django.db.models import Sum
from django.utils import timezone

from apps.checkin.models import CheckIn
from apps.events.models import RoleSkill, SignUp
from apps.hours.models import HourEntry
from apps.profiles import sections
from apps.profiles.models import MemberSkill


@dataclass
class Counts:
    days: int = 0  # days signed up for (a cancelled day is left out)
    past: int = 0  # of those, days that have ended
    came: int = 0  # of the past ones: checked in, or hours verified for the day
    next_at: datetime | None = None  # start of the next day (or the one in progress)
    next_on: date | None = None  # the same, as a date on the venue's own clock
    last_at: datetime | None = None
    last_on: date | None = None  # the latest day they came to
    minutes: int = 0  # verified hours here

    @property
    def missed(self):
        return self.past - self.came

    @property
    def upcoming(self):
        return self.days - self.past

    def share(self, minimum):
        """The percent of past days they came to, or None until `minimum` past days exist."""
        return round(100 * self.came / self.past) if self.past >= minimum else None


@dataclass
class Roster:
    people: dict = field(default_factory=dict)  # user id -> Counts
    came: set = field(default_factory=set)  # (user id, event id) pairs they came to


def roster(org):
    """Everyone with a sign-up or verified hours at this nonprofit, with counts from its own days. Five queries, whatever the size."""
    now = timezone.now()
    hours = HourEntry.objects.filter(org=org, status="verified")
    came = set(CheckIn.objects.filter(event__org=org).values_list("user_id", "event_id"))
    came |= set(hours.filter(event__isnull=False).values_list("user_id", "event_id"))
    people = defaultdict(Counts)
    rows = SignUp.objects.filter(event__org=org).exclude(event__status="cancelled")
    for user_id, event_id, start, end, zone in rows.values_list(
        "user_id", "event_id", "event__starts_at", "event__ends_at", "event__timezone"
    ):
        counts = people[user_id]
        counts.days += 1
        local = start.astimezone(ZoneInfo(zone)).date()
        if end > now:
            if counts.next_at is None or start < counts.next_at:
                counts.next_at, counts.next_on = start, local
            continue
        counts.past += 1
        if (user_id, event_id) in came:
            counts.came += 1
            if counts.last_at is None or start > counts.last_at:
                counts.last_at, counts.last_on = start, local
    for user_id, minutes in (
        hours.values("user_id").annotate(total=Sum("minutes")).values_list("user_id", "total")
    ):
        people[user_id].minutes = minutes
    return Roster(dict(people), came)


def used_skills(org, ids, found):
    """{user id: [skill keys]} that the roles each person held here asked for, on days they came to."""
    held = [
        (user_id, role_id)
        for user_id, event_id, role_id in SignUp.objects.filter(
            event__org=org, user_id__in=ids, role__isnull=False
        ).values_list("user_id", "event_id", "role_id")
        if (user_id, event_id) in found.came
    ]
    by_role = defaultdict(list)
    for role_id, skill in RoleSkill.objects.filter(
        role_id__in={role_id for _user, role_id in held}
    ).values_list("role_id", "skill"):
        by_role[role_id].append(skill)
    result = defaultdict(list)
    for user_id, role_id in held:
        result[user_id] += [s for s in by_role[role_id] if s not in result[user_id]]
    return result


def declared_skills(ids, viewer=None):
    """{user id: [skill keys]} that people declared, for those whose Skills section `viewer` may see (one rule, apps.audience; no viewer reads as a visitor). A nonprofit role opens nothing by itself."""
    seen = [
        pk for pk, (_handle, keys) in sections.many(viewer, ids).items() if sections.SKILLS in keys
    ]
    result = defaultdict(list)
    for user_id, skill in MemberSkill.objects.filter(user_id__in=seen).values_list(
        "user_id", "skill"
    ):
        result[user_id].append(skill)
    return result


def history(org, user, found, limit=60):
    """The person's days here, newest first: (day, state) with state coming, came, missed or cancelled."""
    now, rows = timezone.now(), []
    signups = SignUp.objects.filter(event__org=org, user=user).select_related("event")
    for signup in signups.order_by("-event__starts_at")[:limit]:
        event = signup.event
        if event.is_cancelled:
            state = "cancelled"
        elif event.ends_at > now:
            state = "coming"
        else:
            state = "came" if (user.pk, event.pk) in found.came else "missed"
        rows.append((event, state))
    return rows
