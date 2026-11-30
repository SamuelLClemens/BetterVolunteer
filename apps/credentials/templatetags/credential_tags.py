"""The row of Settings > Privacy that leads to the credentials page (PS1); drawn only while issuing is on for the member."""

from django import template

from apps.credentials import issue

register = template.Library()


@register.inclusion_tag("credentials/_privacy_row.html", takes_context=True)
def credentials_row(context):
    """Show the row when this member may hold credentials."""
    user = getattr(context.get("request"), "user", None)
    return {"show": bool(user and user.is_authenticated and issue.may_hold(user))}
