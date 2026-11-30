"""Status reminders (S2): for each member with verified hours, which E4 notice is due today. Reads hours, writes only add-only notices; a second run the same day sends nothing twice (the notice key), and a member gets at most one in `min_days_between` days."""

from datetime import timedelta
from itertools import groupby

from django.utils import timezone

from apps.hours.models import HourEntry
from apps.notify import services as notices
from apps.notify.models import Notice
from apps.notify.statuskinds import STATUS_ACTIVE, STATUS_FRUIT

from . import status
from .status import add_months


def due(line, today, cfg=None):
    """The reminders whose window holds `today`, soonest event first: (event day, kind, key, facts).

    A window opens at its lead and closes the day before the event, so a day the job missed is made up later and a stale
    one is never sent. Nothing about a step before `effective_from` is sent (nothing outdates before it)."""
    cfg = cfg or status.config()
    mine = []

    def add(opens, closes, event_day, kind, key, **facts):
        if opens <= today <= closes:
            mine.append((event_day, kind, key, facts))

    end, level = line.active_end, line.level
    add(
        end - timedelta(days=cfg.active_lead_days),
        end - timedelta(days=1),
        end,
        STATUS_ACTIVE,
        f"soon-{end}",
        event="soon",
        date=end.isoformat(),
        need=-(-line.need_minutes // 60),
        level=level,
    )
    add(
        end,
        line.safe_until - timedelta(days=1),
        end,
        STATUS_ACTIVE,
        f"ended-{end}",
        event="ended",
        safe_until=line.safe_until.isoformat(),
        level=level,
        date=end.isoformat(),
        need=0,
    )
    if line.safe_until >= cfg.effective_from:
        leads = sorted(cfg.fade_leads_months, reverse=True)
        for index, months in enumerate(leads):
            closes = (
                add_months(line.safe_until, -leads[index + 1]) - timedelta(days=1)
                if index + 1 < len(leads)
                else line.safe_until - timedelta(days=1)
            )
            add(
                add_months(line.safe_until, -months),
                closes,
                line.safe_until,
                STATUS_FRUIT,
                f"fade-{line.safe_until}-{months}m",
                event="fade",
                date=line.safe_until.isoformat(),
                level=level,
            )
    for day, to in line.steps:
        # The fade's own notices cover the first month, and Apple's one step is that same day.
        if (
            level <= 1
            or day < cfg.effective_from
            or day <= line.safe_until + timedelta(days=cfg.stepdown_lead_days)
        ):
            continue
        add(
            day - timedelta(days=cfg.stepdown_lead_days),
            day - timedelta(days=1),
            day,
            STATUS_FRUIT,
            f"step-{day}",
            event="step",
            date=day.isoformat(),
            level=to + 1,
            to=to,
        )
    return sorted(mine, key=lambda item: item[0])


def _members():
    """Each member's verified (worked_on, minutes) pairs, one member at a time."""
    rows = (
        HourEntry.objects.filter(status="verified")
        .order_by("user_id")
        .values_list("user_id", "worked_on", "minutes")
    )
    for user_id, group in groupby(rows.iterator(), key=lambda row: row[0]):
        yield user_id, [(day, minutes) for _, day, minutes in group]


def run(today=None):
    """Send what is due. Returns (members checked, reminders sent); a no-op while the switch is off."""
    cfg = status.config()
    if not cfg.enabled:
        return 0, 0
    today = today or timezone.localdate()
    since = timezone.now() - timedelta(days=cfg.min_days_between)
    kinds = [STATUS_ACTIVE, STATUS_FRUIT]
    recent = set(
        Notice.objects.filter(kind__in=kinds, created_at__gte=since).values_list(
            "user_id", flat=True
        )
    )
    checked = sent = 0
    for user_id, hours in _members():
        checked += 1
        line = status.timeline(hours, cfg)
        if line is None or user_id in recent:
            continue
        for _, kind, key, facts in due(line, today, cfg):
            if Notice.objects.filter(user_id=user_id, kind=kind, key=key).exists():
                continue  # already told (the next one waits for the month to pass)
            if notices.send(user_id, kind, key=key, **facts):
                sent += 1
            break
    return checked, sent
