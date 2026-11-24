"""Connections pages (PV1b): the member's own page of requests, connections and requests sent, and the POSTs that ask, accept, decline, withdraw and remove. Each acts only on the signed-in member's own side of a row; anyone else's row, or one in another state, is a 404. Plain forms: everything works without JavaScript."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST, require_safe

from apps.profiles import services as profiles
from apps.social.models import Preference

from . import connections, pages
from .limits import limits
from .models import ASKED, CONNECTED, DECLINED, Connection


def _unknown():
    """The refusal for a member nobody may ask: the same words as for someone the asker does not know."""
    return connections.RuleError(
        _("You can ask people you volunteered beside, or whose profile you can open.")
    )


def noindex(response):
    response["X-Robots-Tag"] = "noindex, nofollow"
    return response


@require_safe
@login_required
@never_cache
def index(request):
    """The member's Connections page; nobody else's is ever drawn here."""
    context = {"page": pages.page(request.user), "wait": limits().ask_again_days}
    return noindex(render(request, "audience/connections.html", context))


def back(request, fallback="audience:connections"):
    """Back to the page the button was on (a path on this site only), else `fallback`."""
    target = request.POST.get("next", "")
    allowed = url_has_allowed_host_and_scheme(
        target, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    )
    return redirect(target if target and allowed else fallback)


def _target(post):
    """The member a button names: by profile handle (a profile page) or by the code of People you may have met. None for anything unknown or closed, which reads the same as someone the asker does not know."""
    handle, code = post.get("handle", ""), post.get("code", "")
    if handle:
        profile = profiles.find(handle)
        user = profile.user if profile is not None else None
    elif code:
        found = Preference.objects.select_related("user").filter(code=code).first()
        user = found.user if found is not None else None
    else:
        user = None
    return user if user is not None and user.is_active else None


@require_POST
@login_required
def ask(request):
    """Ask a member to connect. The answer reads the same whether they will see it or have blocked the asker."""
    other = _target(request.POST)
    try:
        if other is None:
            raise _unknown()
        row = connections.ask(request.user, other)
    except connections.RuleError as error:
        messages.error(request, str(error))
    else:
        if row.state == CONNECTED:
            messages.success(request, _("You are now connected."))
        else:
            messages.success(request, _("Your request was sent."))
    return back(request)


def _row(pk, **where):
    row = Connection.objects.select_related("asker", "asked").filter(pk=pk, **where).first()
    if row is None:
        raise Http404
    return row


@require_POST
@login_required
def accept(request, pk):
    row = _row(pk, asked=request.user, state=ASKED)
    if connections.accept(request.user, row.asker):
        messages.success(request, _("You are now connected."))
    return redirect("audience:connections")


@require_POST
@login_required
def decline(request, pk):
    row = _row(pk, asked=request.user, state=ASKED)
    if connections.decline(request.user, row.asker):
        messages.success(request, _("Request declined. They are not told."))
    return redirect("audience:connections")


@require_POST
@login_required
def withdraw(request, pk):
    row = _row(pk, asker=request.user, state__in=(ASKED, DECLINED))
    if connections.withdraw(request.user, row.asked):
        messages.success(request, _("Your request was withdrawn."))
    return redirect("audience:connections")


@require_POST
@login_required
def remove(request, pk):
    me = request.user
    row = _row(pk, state=CONNECTED)
    if me.pk not in (row.asker_id, row.asked_id):
        raise Http404
    other = row.asked if row.asker_id == me.pk else row.asker
    if connections.remove(me, other):
        messages.success(request, _("The connection was removed."))
    return redirect("audience:connections")
