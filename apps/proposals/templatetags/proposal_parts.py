"""The proposal part of a day's page (slice EV1): for a day that came from a proposal, the risk statement with a tick that also signs the person up, and a report button. Nothing is drawn while the switch is off, for a visitor, or for a day that never came from a proposal."""

from django import template

from apps.proposals import rules, texts

register = template.Library()


@register.inclusion_tag("proposals/_panel.html", takes_context=True)
def proposal_panel(context, event):
    user = context["request"].user
    if not user.is_authenticated or not rules.risk_needed(event):
        return {"show": False}
    return {
        "show": True,
        "event": event,
        "done": rules.ticked(user, event),
        "risk_title": texts.RISK_TITLE,
        "risk_body": texts.RISK_BODY,
    }
