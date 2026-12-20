"""Template filters `wdate` and `wsent` (for a date inside a sentence): like `date`, with the month in the form the active language writes beside a day (see apps/core/datewords.py)."""

from django import template

from apps.core.datewords import wdate_format, wdate_sentence

register = template.Library()


@register.filter
def wdate(value, fmt):
    """`{{ day|wdate:"j F Y" }}`: empty for an empty value, as `date` does."""
    if value in (None, ""):
        return ""
    return wdate_format(value, str(fmt))


@register.filter
def wsent(value, fmt):
    """`{{ month|wsent:"F Y" }}` inside a sentence: lower-case month in ru, uk and vi; a heading keeps `wdate`."""
    if value in (None, ""):
        return ""
    return wdate_sentence(value, str(fmt))
