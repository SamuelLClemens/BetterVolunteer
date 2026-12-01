"""Template filter: the time zone abbreviation beside a time, only where it tells the reader something (a country with several zones)."""

from django import template
from django.utils import timezone
from django.utils.dateformat import format as date_format

from apps.core import country

register = template.Library()


def _single_zone_names():
    """The zones that are the only zone of their country: a label there adds nothing (Israel has one clock)."""
    return {
        country.time_zones(code)[0]
        for code in country.codes()
        if len(country.time_zones(code)) == 1
    }


@register.filter(expects_localtime=True)
def zone_label(moment):
    """`{{ starts_at|zone_label }}` inside `{% timezone %}`: "CST" in the United States, nothing in a one-zone country."""
    if getattr(timezone.get_current_timezone(), "key", "") in _single_zone_names():
        return ""
    return date_format(moment, "T")
