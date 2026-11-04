"""Template tags for report and hide (E3a): the report control on a public profile, and the notice an owner reads when something of theirs is hidden."""

from django import template
from django.urls import reverse

from apps.safety import hide
from apps.safety.forms import ReportForm

register = template.Library()


@register.inclusion_tag("safety/_report_profile.html", takes_context=True)
def report_profile(context, handle):
    """The way to report the profile of someone else: a form for a signed-in member, a link to sign in for a visitor."""
    return {
        "user": context["user"],
        "form": ReportForm(),
        "action": reverse("safety:report_profile", kwargs={"handle": handle}),
        "next_query": context.get("next_query", ""),
    }


@register.inclusion_tag("safety/_hidden.html")
def hidden_notice(user):
    """What the member is told is hidden (nothing is drawn when nothing is)."""
    return {"told": hide.for_owner(user)}
