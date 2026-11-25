"""Template tags that put crews on a volunteer day's page (slice SO1): the member's own held place, and the panel with the held-places line, the crew sign-up and the buddy share. Each draws nothing while both switches are off, and costs no query then."""

from django import template
from django.templatetags.static import static
from django.urls import reverse
from django.utils.html import format_html

from apps.events import services as events

from .. import buddy, config, holds, pagedata, rules
from ..models import CrewDay

register = template.Library()


@register.simple_tag
def crew_styles():
    """The stylesheet of the crews part of a day's page, for the page's head: nothing while both switches are off."""
    if not config.any_enabled():
        return ""
    return format_html('<link rel="stylesheet" href="{}">', static("crews/crews.css"))


@register.simple_tag(takes_context=True)
def crew_hold(context, event):
    """The place held for the signed-in member on this day, or None; the day page offers it as its main action."""
    user = context["request"].user
    if not config.any_enabled() or not user.is_authenticated:
        return None
    return holds.own_live(user, event)


def _member_part(request, event, data, checkin):
    """What a signed-in member may do about crews and friends on an open day without roles."""
    user = request.user
    own = holds.own_live(user, event)
    joined = events.signed_up(user, event)
    free = event.spots_left is None or event.spots_left > 0
    data["hold"] = own
    # the page head offers a held place as its main action unless the check-in panel takes that spot
    data["head_offers_hold"] = own is not None and not (
        checkin is not None and checkin.active and not event.remote
    )
    if config.crews_enabled():
        days = CrewDay.objects.filter(event=event, crew__members__user=user)
        data["signed_crews"] = list(days.select_related("crew"))
        made = {day.crew_id for day in data["signed_crews"]}
        mine = list(rules.mine(user))
        data[
            "start_crew"
        ] = not mine  # the day page is where a member without a crew learns they can start one
        if free:
            data["crews"] = [
                crew for crew in mine if crew.size >= config.min_size() and crew.pk not in made
            ]
    if config.buddy_enabled() and joined:
        share = buddy.live_share(user, event)
        data["share"] = share
        if share is None:
            data["can_share"] = free
        else:
            link = reverse("crews:buddy_claim", kwargs={"token": share.token})
            data["share_url"] = request.build_absolute_uri(link)
            data["share_links"] = buddy.share_links(
                data["share_url"], event.title, pagedata.name_of(user)
            )


@register.inclusion_tag("crews/_panel.html", takes_context=True)
def crew_panel(context, event):
    """The crews part of a day's page."""
    if not config.any_enabled():
        return {"show": False}
    request = context["request"]
    data = {
        "show": True,
        "event": event,
        "held": event.held_count,
        "csrf_token": context.get("csrf_token"),
    }
    open_day = event.org.is_approved and not event.is_cancelled and not event.has_ended
    if request.user.is_authenticated and open_day and not event.roles.exists():
        _member_part(request, event, data, context.get("cs"))
    return data
