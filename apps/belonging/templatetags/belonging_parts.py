"""Template tags that put this slice on other apps' pages (SO2): the part of a day's page (the recap, how many connections are going, the follow button), the follow button on a nonprofit's page, the team's link to report what a day came to, and the row in Settings > Privacy. Each draws nothing while its switch is off, and costs no query then."""

from django import template
from django.templatetags.static import static
from django.utils.html import format_html

from apps.events import services as events

from .. import access, chat, config, follows
from ..models import Recap

register = template.Library()


@register.simple_tag
def belonging_styles():
    """The stylesheet of this slice's part of a page, for the page's head: nothing while every switch is off."""
    if not config.any_enabled():
        return ""
    return format_html('<link rel="stylesheet" href="{}">', static("belonging/belonging.css"))


def _follow_data(request, org):
    user = request.user
    if org.kind != "nonprofit" or not org.is_approved or not access.may_follow(user):
        return {}
    return {
        "follow_org": org,
        "following": follows.is_following(user, org),
        "next": request.get_full_path(),
    }


@register.inclusion_tag("belonging/_panel.html", takes_context=True)
def belonging_panel(context, event):
    """The part of a volunteer day's page that belongs to this slice."""
    if not config.any_enabled():
        return {"show": False}
    request = context["request"]
    user = request.user
    data = {"event": event, "csrf_token": context.get("csrf_token")}
    if user.is_authenticated:
        if access.may_recap(user):
            data["recap"] = Recap.objects.filter(user=user, event=event).first()
        data["going"] = follows.going_count(user, event)
        if access.may_chat(user):
            win = chat.state_for(user, event)
            if win is not None and win.state != chat.CLOSED:
                data["chat"] = win
        data.update(_follow_data(request, event.org))
    data["show"] = bool(
        data.get("recap") or data.get("going") or data.get("follow_org") or data.get("chat")
    )
    return data


@register.inclusion_tag("belonging/_follow.html", takes_context=True)
def follow_button(context, org):
    """Follow or stop following a nonprofit, on its own page."""
    data = _follow_data(context["request"], org)
    return {**data, "show": bool(data), "org": org, "csrf_token": context.get("csrf_token")}


@register.inclusion_tag("belonging/_outcome_link.html")
def outcome_link(event, org):
    """The team's link to report what a finished day came to: only while recaps are on, only for a nonprofit's finished day."""
    show = bool(config.recaps_enabled() and events.runs_days(org) and event.has_ended)
    return {"show": show, "event": event, "org": org}


@register.inclusion_tag("belonging/_privacy_row.html")
def privacy_row():
    """The row of Settings > Privacy about recaps, following and going."""
    on = any(
        (
            config.recaps_enabled(),
            config.follows_enabled(),
            config.going_enabled(),
            config.calm_enabled(),
        )
    )
    return {"show": on, "link": config.follows_enabled() or config.going_enabled()}
