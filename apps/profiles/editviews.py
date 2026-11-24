"""The owner's editor pages (PV1b): the profile in edit mode (the pencil), Settings > Privacy (every part with its audience in one place), and the POSTs that set one part, every part at once and the first-run setup. Plain forms inside <details>: everything works without JavaScript."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST, require_safe

from apps.audience import connections
from apps.audience.models import CHOSEN
from apps.social import meet

from . import editor, sections, services
from .views import _render

BACKS = {"edit": "profiles:edit", "privacy": "profiles:privacy", "me": "profiles:me"}


@require_safe
@login_required
@never_cache
def edit(request):
    """The member's own profile in edit mode: an audience chip on every part, each opening its choice in place."""
    profile = services.profile_for(request.user)
    return _render(
        request, profile, owner_view=True, extra=editor.context_for(request.user, profile)
    )


@require_safe
@login_required
@never_cache
def privacy(request):
    """Settings > Privacy: every part of the profile with its audience, every part at once, and where connections, lists, messages and People you may have met stand."""
    user = request.user
    profile = services.profile_for(user)
    context = editor.context_for(user, profile) | {
        "profile": profile,
        "reach": sections.reach(sections.items(profile)),
        "connected": len(connections.connections_of(user)),
        "waiting": len(connections.incoming(user)),
        "findable": meet.is_discoverable(user),
    }
    response = render(request, "profiles/privacy.html", context)
    response["X-Robots-Tag"] = "noindex, nofollow"
    return response


def _back(request, anchor=""):
    target = reverse(BACKS.get(request.POST.get("back", ""), "profiles:edit"))
    return redirect(f"{target}#{anchor}" if anchor else target)


def _chosen(request):
    chosen = request.POST.get("audience", "")
    return chosen, request.POST.getlist("lists") if chosen == CHOSEN else []


@require_POST
@login_required
def part(request):
    """Set who sees one part, then back to the same part of the page the form was on."""
    key = request.POST.get("key", "")
    chosen, list_ids = _chosen(request)
    if key not in sections.KEYS:
        messages.error(request, _("Choose who can see this part."))
        return _back(request)
    try:
        editor.set_part(request.user, key, chosen, list_ids)
    except ValueError:
        messages.error(request, editor.refusal(request.user, chosen, list_ids))
    else:
        messages.success(
            request,
            _("Saved. %(part)s: %(audience)s.")
            % {
                "part": editor.LABELS[key],
                "audience": editor.chip_for(request.user, key).audience_label,
            },
        )
    return _back(request, f"part-{key}")


@require_POST
@login_required
def every_part(request):
    """Give every part the same audience (Settings > Privacy)."""
    chosen, list_ids = _chosen(request)
    try:
        editor.set_all(request.user, chosen, list_ids)
    except ValueError:
        messages.error(request, editor.refusal(request.user, chosen, list_ids))
    else:
        messages.success(request, _("Saved: every part of your profile has the same audience."))
    return _back(request, "all")


@require_POST
@login_required
def setup(request):
    """The first-run step: the suggested setup, or keep everything as it is."""
    try:
        editor.set_up(request.user, request.POST.get("choice", ""))
    except ValueError:
        messages.error(request, _("Choose the suggested setup or keep it as it is."))
    else:
        messages.success(request, _("Saved. Change any part at any time with the pencil."))
    return _back(request)
