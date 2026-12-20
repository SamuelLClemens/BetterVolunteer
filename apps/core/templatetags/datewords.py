"""Template filter `wdate`: like `date`, with the month in the form the active language writes beside a day (see apps/core/datewords.py)."""

from django import template

from apps.core.datewords import wdate_format

register = template.Library()


@register.filter
def wdate(value, fmt):
    """`{{ day|wdate:"j F Y" }}`: empty for an empty value, as `date` does."""
    if value in (None, ""):
        return ""
    return wdate_format(value, str(fmt))
