"""The public "usually replies within" line for a nonprofit's page (slice N1): empty while `badge_enabled` is off (legal item 583)."""

from django import template

from apps.responses import services

register = template.Library()


@register.inclusion_tag("responses/_badge.html")
def reply_badge(org):
    return {"line": services.badge_line(org)}
