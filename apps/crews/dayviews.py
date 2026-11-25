"""The actions on a volunteer day's page (slice SO1), all POST: sign a crew up, take or give back a held place, hold a place for a buddy and give it back. Each answers 404 while its switch is off and returns to the day."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import redirect
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from apps.events import roles
from apps.events import services as events
from apps.orgs.services import RuleError

from . import buddy, config, holds, rules, signup
from .models import Hold


def _day(request, pk):
    day = events.find(request.user, pk)
    if day is None:
        raise Http404
    return day


@require_POST
@login_required
@never_cache
def sign_up(request, pk, event):
    """Sign the crew up for the day: the member who presses joins at once, a place is held for each of the others."""
    if not config.crews_enabled():
        raise Http404
    crew = rules.find_for(request.user, pk)
    if crew is None:
        raise Http404
    day = _day(request, event)
    try:
        signup.sign_up(request.user, crew, day)
    except RuleError as problem:
        messages.error(request, str(problem))
    else:
        messages.success(
            request,
            _(
                "Your crew is signed up. A place is held for each of the others for up to %(hours)d hours."
            )
            % {"hours": config.hold_hours()},
        )
    return redirect(day)


@require_POST
@login_required
@never_cache
def confirm(request, event):
    """Take the place a crew held for the member."""
    if not config.any_enabled():
        raise Http404
    day = _day(request, event)
    try:
        holds.confirm(request.user, day)
    except RuleError as problem:
        messages.error(request, str(problem))
    else:
        messages.success(request, roles.JOIN_MESSAGES["joined"]())
    return redirect(day)


@require_POST
@login_required
@never_cache
def release(request, event):
    """Give a held place back."""
    if not config.any_enabled():
        raise Http404
    day = _day(request, event)
    try:
        holds.release(request.user, day)
    except RuleError as problem:
        messages.error(request, str(problem))
    else:
        messages.success(request, _("The place was given back."))
    return redirect(day)


@require_POST
@login_required
@never_cache
def buddy_share(request, event):
    """Hold one place on the day for a friend."""
    if not config.buddy_enabled():
        raise Http404
    day = _day(request, event)
    try:
        buddy.share(request.user, day)
    except RuleError as problem:
        messages.error(request, str(problem))
    else:
        messages.success(request, _("A place is held for your friend. Send them the link below."))
    return redirect(day)


@require_POST
@login_required
@never_cache
def buddy_cancel(request, hold):
    """Give the place held for a friend back."""
    if not config.buddy_enabled():
        raise Http404
    found = (
        Hold.objects.filter(pk=hold, kind="buddy", sharer=request.user)
        .select_related("event")
        .first()
    )
    if found is None:
        raise Http404
    try:
        buddy.cancel(request.user, found.pk)
    except RuleError as problem:
        messages.error(request, str(problem))
    else:
        messages.success(request, _("The place was given back."))
    return redirect(found.event)
