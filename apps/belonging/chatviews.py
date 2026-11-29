"""The pages of the day chat (SO2): read and write in it, report a message and block its author. Every page answers 404 to anyone who may not be in the chat (switch off, a minor, not signed up for the day), so nobody learns that a chat exists. A message that is refused is shown again in the box instead of being lost."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST

from apps.events.models import Event
from apps.orgs.services import RuleError

from . import chat, config
from .http import noindex


def _day(event):
    return get_object_or_404(Event.objects.select_related("org"), pk=event)


def _page(request, day, win, draft=""):
    shown = []
    if win.state in (chat.OPEN, chat.READ_ONLY):
        shown = [
            {
                "pk": row.pk,
                "name": row.author.display_name or _("A member"),
                "body": row.body,
                "when": row.created_at,
                "mine": row.author_id == request.user.pk,
            }
            for row in chat.visible(request.user, day)
        ]
    context = {
        "event": day,
        "win": win,
        "chat": shown,
        "can_write": win.state == chat.OPEN,
        "reasons": config.reasons(),
        "max_chars": config.message_max(),
        "draft": draft,
        "opens": config.opens_hours_before(),
        "after": config.read_only_hours_after(),
    }
    return noindex(render(request, "belonging/chat.html", context))


@require_http_methods(["GET", "POST"])
@login_required
@never_cache
def room(request, event):
    """The day's chat: the messages, and while it is open a box to write in."""
    day = _day(event)
    win = chat.state_for(request.user, day)
    if win is None:
        raise Http404
    if request.method == "POST":
        text = request.POST.get("body", "")
        try:
            chat.post(request.user, day, text)
        except RuleError as problem:
            messages.error(request, str(problem))
            return _page(request, day, win, draft=text[: config.message_max()])
        return redirect("belonging:chat", event=day.pk)
    return _page(request, day, win)


def _reading(request, event):
    day = _day(event)
    win = chat.state_for(request.user, day)
    if win is None or win.state not in (chat.OPEN, chat.READ_ONLY):
        raise Http404
    return day


@require_POST
@login_required
@never_cache
def report(request, event, message):
    """Report another member's message: the same thanks whether it was recorded or already reported."""
    day = _reading(request, event)
    try:
        chat.report(request.user, day, message, request.POST.get("reason", ""))
    except RuleError as problem:
        messages.error(request, str(problem))
    else:
        messages.success(request, _("Thank you. Our team will look at it."))
    return redirect("belonging:chat", event=day.pk)


@require_POST
@login_required
@never_cache
def block(request, event, message):
    """Silently block the author of a message."""
    day = _reading(request, event)
    try:
        chat.block(request.user, day, message)
    except RuleError as problem:
        messages.error(request, str(problem))
    else:
        messages.success(
            request, _("Done. You will not see their messages, and they are not told.")
        )
    return redirect("belonging:chat", event=day.pk)
