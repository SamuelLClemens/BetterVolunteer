"""Template tags that put the journal on other apps' pages (JR1): the row in Settings > Privacy, the "One year ago today" card on the home page, and the journal's stylesheet. Each draws nothing while its switch is off, and costs no query then."""

from django import template
from django.templatetags.static import static
from django.utils.html import format_html

from .. import access, config, year_ago

register = template.Library()


@register.simple_tag
def memories_styles():
    """The stylesheet of the journal's part of a page, for the page's head: nothing while every switch is off."""
    if not config.any_enabled():
        return ""
    return format_html('<link rel="stylesheet" href="{}">', static("memories/memories.css"))


@register.inclusion_tag("memories/_privacy_row.html")
def memories_privacy_row():
    """The row of Settings > Privacy about the journal."""
    return {"show": config.journal_enabled(), "photos": config.photos_enabled()}


@register.inclusion_tag("memories/_year_ago.html", takes_context=True)
def year_ago_card(context):
    """The member's entries from one year ago today, on the home page: private to the member."""
    user = context["request"].user
    if not user.is_authenticated or not access.may_year_ago(user):
        return {"show": False}
    found = year_ago.entries_for(user)
    return {"show": bool(found), "entries": found}
