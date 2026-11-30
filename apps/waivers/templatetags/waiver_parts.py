"""The waiver part of a day's page (slice C14): a notice with a link to read and accept the current waiver, or a line that it was accepted. Nothing is drawn while the switch is off, for a visitor, or for a day that asks for none."""

from django import template

from apps.waivers import rules
from apps.waivers.models import Acceptance

register = template.Library()


@register.inclusion_tag("waivers/_panel.html", takes_context=True)
def waiver_panel(context, event):
    request = context["request"]
    waiver = rules.needed(event)
    if waiver is None or not request.user.is_authenticated:
        return {"show": False}
    done = Acceptance.objects.filter(user=request.user, waiver=waiver).exists()
    return {"show": True, "event": event, "waiver": waiver, "done": done}
