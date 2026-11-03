"""Notice pages: the signed-in member's own list, the POSTs that mark notices read, and their email choices."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import redirect, render
from django.utils.translation import get_language
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST, require_safe

from . import kinds, services
from .limits import limits


def _private(response):
    response["X-Robots-Tag"] = "noindex, nofollow"
    return response


@require_safe
@login_required
@never_cache
def notices(request):
    """The member's own notices, newest first; nobody else's are ever drawn here."""
    context = {
        "shown": services.recent(request.user),
        "unread": services.unread_count(request.user),
        "limit": limits().shown,
    }
    return _private(render(request, "notify/list.html", context))


@require_POST
@login_required
def read(request, pk):
    """Mark one of the member's own notices read. Someone else's notice, or none, is a 404."""
    if not services.mark_read(request.user, pk):
        raise Http404
    return redirect("notify:list")


@require_POST
@login_required
def read_all(request):
    services.mark_all_read(request.user)
    return redirect("notify:list")


@require_http_methods(["GET", "HEAD", "POST"])
@login_required
@never_cache
def preferences(request):
    """Which kinds also reach the member's email. The notice in the app stays whatever is chosen here."""
    if request.method == "POST":
        offered = {kind.slug for kind in kinds.emailing()}
        services.save_choices(request.user, offered & set(request.POST.getlist("email")))
        services.remember_language(request.user, get_language())
        messages.success(request, _("Saved. Notices still appear in the app whatever you choose."))
        return redirect("notify:preferences")
    context = {"choices": services.choices(request.user)}
    return _private(render(request, "notify/preferences.html", context))
