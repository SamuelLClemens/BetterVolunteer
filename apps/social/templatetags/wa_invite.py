"""Template tags that draw the Invite via WhatsApp button (slice WA1) on the member home and on a volunteer day's page. Each draws nothing while the switch is off, and costs no query then; never for a member under 18 (`minors.is_minor`)."""

from django import template

from apps.quests import minors

from .. import wa, waconfig

register = template.Library()


def _allowed(request):
    user = request.user
    return waconfig.enabled() and not (user.is_authenticated and minors.is_minor(user))


@register.inclusion_tag("social/_wa_invite.html", takes_context=True)
def wa_invite_site(context):
    """The button that invites a friend to join the site."""
    request = context["request"]
    if not _allowed(request):
        return {"invite": None}
    return {"invite": wa.site_invite(request), "kind": "site"}


@register.inclusion_tag("social/_wa_invite.html", takes_context=True)
def wa_invite_day(context, event):
    """The button that invites a friend to one open volunteer day."""
    request = context["request"]
    if not _allowed(request):
        return {"invite": None}
    return {"invite": wa.day_invite(request, event), "kind": "day"}
