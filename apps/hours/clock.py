"""Start and End (H2): the clock times behind an entry's minutes, read on the wall clock of the place the hours were given, so that midnight and daylight-saving days count the time that really passed."""

from datetime import UTC, datetime, time, timedelta
from typing import NamedTuple
from zoneinfo import ZoneInfo

from django.db.models import Q
from django.utils import timezone
from django.utils.formats import date_format, time_format
from django.utils.translation import gettext as _

from apps.events.models import DEFAULT_TIMEZONE
from apps.orgs.services import RuleError

from .models import ACTIVE, HourEntry

STEP = 15  # minutes between the times the form offers
SLACK = timedelta(minutes=STEP)  # an End this far ahead of the clock is still taken as now


class Window(NamedTuple):
    """When a stretch began and ended (UTC instants) and the name of the clock it was told on."""

    starts_at: datetime
    ends_at: datetime
    tz: str

    @property
    def minutes(self):
        return int((self.ends_at - self.starts_at).total_seconds() // 60)


def zone_for(org, event=None):
    """The clock a nonprofit's hours are told on: the volunteer day's own, else that of the nonprofit's latest day, else its country's."""
    if event is not None:
        return event.timezone
    latest = org.events.order_by("-starts_at").values_list("timezone", flat=True).first()
    return latest or DEFAULT_TIMEZONE.get(org.country, "UTC")


def zone_is_known(org, event=None):
    """Whether `zone_for` is the nonprofit's real clock and not a guess: a volunteer day, a day it posted, or a country with one zone (Israel)."""
    return event is not None or org.country == "IL" or org.events.exists()


def show(at):
    """A time of day in the reader's language and format."""
    return time_format(at, "TIME_FORMAT")


def steps():
    """Every time the form offers, in steps of 15 minutes: (value "09:15", label)."""
    return [
        (f"{hour:02d}:{minute:02d}", show(time(hour, minute)))
        for hour in range(24)
        for minute in range(0, 60, STEP)
    ]


def parse(value):
    hour, minute = value.split(":")
    return time(int(hour), int(minute))


def _instant(day, at, zone):
    """The UTC instant of a wall-clock time. A time the clocks skip over (spring forward) is refused rather than moved; one that happens twice (fall back) is its first."""
    local = datetime.combine(day, at, tzinfo=zone)
    instant = local.astimezone(UTC)
    if instant.astimezone(zone).replace(tzinfo=None) != local.replace(tzinfo=None):
        raise RuleError(
            _("The clocks go forward on %(date)s, so %(time)s does not exist. Pick another time.")
            % {"date": date_format(day, "DATE_FORMAT"), "time": show(at)}
        )
    return instant


def window_for(worked_on, start, end, tz):
    """Start and End as the clock reads on `worked_on` in `tz`; an End at or before the Start is on the next day.

    The two are turned into instants before they are subtracted, so `minutes` is the time that passed: 01:00 to 04:00 is two hours the night the clocks go forward and four the night they go back."""
    zone = ZoneInfo(tz)
    ends_on = worked_on if end > start else worked_on + timedelta(days=1)
    return Window(_instant(worked_on, start, zone), _instant(ends_on, end, zone), tz)


def after(start, minutes, tz):
    """The window of `minutes` from `start`, cut to the minute: a check-in's exact minutes with the clock times they began at."""
    begin = start.astimezone(UTC).replace(second=0, microsecond=0)
    return Window(begin, begin + timedelta(minutes=minutes), tz)


def agrees(window, worked_on, minutes):
    """Whether the window is the one the date and minutes describe: it begins on `worked_on` by its own clock and lasts exactly `minutes`."""
    began_on = window.starts_at.astimezone(ZoneInfo(window.tz)).date()
    return window.ends_at - window.starts_at == timedelta(minutes=minutes) and began_on == worked_on


def check_window(user, window, worked_on, minutes, now=None, ignore=()):
    """Hand-logged hours: the window is the one the date and minutes describe (a bug if not), not ahead of the clock, and not at the same time as other hours this person logged (not counting the entries in `ignore`: the one being edited and the one it corrects, H3)."""
    if not agrees(window, worked_on, minutes):
        raise ValueError("the window does not match the date and minutes")
    now = now or timezone.now()
    if window.ends_at > now + SLACK:
        raise RuleError(_("Those hours have not happened yet."))
    clash = (
        HourEntry.objects.filter(user=user, status__in=ACTIVE)
        .filter(
            Q(starts_at__lt=window.ends_at, ends_at__gt=window.starts_at)
            | Q(  # hours a check-in made before H2 have no clock times: its own stay stands for them (H4)
                starts_at__isnull=True,
                checkin__checked_in_at__lt=window.ends_at,
                checkin__checked_out_at__gt=window.starts_at,
            )
        )
        .exclude(pk__in=ignore)
        .select_related("org")
        .first()
    )
    if clash is not None:
        raise RuleError(
            _("These hours overlap hours you already logged at %(org)s on %(date)s.")
            % {"org": clash.org.name, "date": date_format(clash.worked_on, "DATE_FORMAT")}
        )
