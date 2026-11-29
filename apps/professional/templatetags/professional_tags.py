"""Template helpers of the professional side (G11): minutes as hours and minutes, and the row of Settings > Privacy that leads to the professional page."""

from django import template
from django.utils.translation import gettext as _

from apps.professional import config

register = template.Library()


@register.filter
def hm(minutes):
    """Minutes as "12 h 30 min", "12 h" or "45 min"; anything that is not a whole number reads as 0 min."""
    try:
        whole = max(int(minutes), 0)
    except (TypeError, ValueError):
        whole = 0
    hours, rest = divmod(whole, 60)
    if hours and rest:
        return _("%(hours)s h %(minutes)s min") % {"hours": hours, "minutes": rest}
    if hours:
        return _("%(hours)s h") % {"hours": hours}
    return _("%(minutes)s min") % {"minutes": rest}


@register.inclusion_tag("professional/_privacy_row.html")
def professional_row():
    """The row of Settings > Privacy about the professional side."""
    return {"show": config.page_enabled()}
