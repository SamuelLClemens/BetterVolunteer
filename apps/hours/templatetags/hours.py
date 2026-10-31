"""Template filters for hours: lengths of time, dates and how long an entry has waited, each isolated so right-to-left pages keep them in order."""

from datetime import timedelta

from django import template
from django.utils import timezone
from django.utils.formats import date_format
from django.utils.html import format_html
from django.utils.timesince import timesince
from django.utils.translation import gettext as _

from apps.hours import clock
from apps.hours.services import format_duration

register = template.Library()


@register.filter
def duration(minutes):
    """Minutes as words; the bdi keeps "2 h 30 min" in order inside a right-to-left line."""
    return format_html("<bdi>{}</bdi>", format_duration(minutes or 0))


@register.filter
def times(entry):
    """The clock times of hours logged with a Start and End, on the clock of the place and in the reader's format; empty for hours logged by length only."""
    window = entry.local_times
    if window is None:
        return ""
    begin, end = window
    text = f"{clock.show(begin.time())} – {clock.show(end.time())}"
    if end.date() != begin.date():
        text = _("%(span)s (next day)") % {"span": text}
    return format_html("<bdi>{}</bdi>", text)


@register.filter
def waited(created_at):
    """How long an entry has waited, in the largest unit; the first hour reads as just submitted."""
    if timezone.now() - created_at < timedelta(hours=1):
        return _("Submitted just now")
    return _("Waiting for %(time)s") % {"time": timesince(created_at, depth=1)}


@register.filter
def day(value):
    """A date in the reader's language and format."""
    return format_html("<bdi>{}</bdi>", date_format(value, "DATE_FORMAT")) if value else ""


@register.filter
def moment(value):
    """A date and time on the reader's clock."""
    local = timezone.localtime(value) if value else None
    return format_html("<bdi>{}</bdi>", date_format(local, "DATETIME_FORMAT")) if value else ""
