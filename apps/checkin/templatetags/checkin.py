"""Template tags that put check-in on other apps' pages: the panel on a day, the Now card on member home and the live board for the team."""

from django import template
from django.utils import timezone
from django.utils.formats import date_format
from django.utils.html import format_html

from apps.checkin import consent, readings, recover, services
from apps.checkin.policy import policy

register = template.Library()


def _user(context):
    request = context.get("request")
    user = getattr(request, "user", None)
    return user if user is not None and user.is_authenticated else None


@register.simple_tag(takes_context=True)
def checkin_state(context, event):
    """The signed-in person's check-in state for a day (see `services.State`), or None for a visitor."""
    user = _user(context)
    return services.state_for(user, event) if user else None


@register.inclusion_tag("checkin/_panel.html", takes_context=True)
def checkin_panel(context, event, token="", state=None):
    """Check in, check out, or what came of it, for the signed-in person on this day (`state`: theirs, when already read)."""
    state, user = state or checkin_state(context, event), _user(context)
    now = timezone.now()
    return {
        "event": event,
        "state": state,
        "token": token,
        "csrf_token": context.get("csrf_token"),
        "consented": bool(user)
        and consent.has(user),  # no position is read or sent before the person agreed
        "every": policy().every_minutes,
        "due": readings.due_in(state.checkin, now) if state and state.kind == "here" else 0,
        "offer": recover.offer(user, event, now) if state and state.kind == "lapsed" else None,
    }


@register.inclusion_tag("checkin/_now.html", takes_context=True)
def checkin_now(context):
    """The Now card on member home: a day open for check-in or check-out right now, or the empty state."""
    user = _user(context)
    return {"state": services.now_for(user) if user else None}


@register.inclusion_tag("checkin/_board.html", takes_context=True)
def live_board(context, org):
    """The team's live check-in board: today's days with who is here, who left and which check-ins were flagged."""
    return {"org": org, "days": services.live_days(org)}


@register.filter
def clock(moment, event):
    """A time on the venue's own clock (the day's page and board show the same time), isolated for right-to-left pages."""
    if not moment:
        return ""
    local = moment.astimezone(event.tz if event else timezone.get_current_timezone())
    return format_html("<bdi>{} {}</bdi>", date_format(local, "TIME_FORMAT"), local.tzname())
