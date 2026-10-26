"""Profile pages: the signed-in person's own profile with its visibility choice, the profile as others see it (404 unless the owner made it public), and the POST that changes who sees it."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import redirect, render
from django.templatetags.static import static
from django.urls import reverse
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST, require_safe

from . import services
from .models import PUBLIC


def _og(request, view):
    """Text and picture for a link preview: the name, the level and the verified hours, never an email or a place."""
    return {
        "title": _("%(name)s on Better Volunteer") % {"name": view.name or _("A Better Volunteer")},
        "description": _("%(level)s. Verified volunteer hours: %(hours)s.")
        % {"level": view.standing.level.display_name, "hours": view.stats.hours},
        "image": request.build_absolute_uri(static("core/img/logo-interim.png")),
    }


def _render(request, profile, owner_view):
    view = services.build(profile)
    context = {
        "view": view,
        "og": _og(request, view),
        "profile": profile,
        "standing": view.standing,
        "owner_view": owner_view,
        "is_owner": request.user.is_authenticated and request.user.pk == profile.user_id,
        "share_url": request.build_absolute_uri(
            reverse("profiles:detail", kwargs={"handle": profile.handle})
        ),
    }
    return render(request, "profiles/profile.html", context)


@require_safe
@login_required
@never_cache
def me(request):
    """The person's own profile, with the choice of who sees it and the link to share."""
    return _render(request, services.profile_for(request.user), owner_view=True)


@require_safe
@never_cache
def detail(request, handle):
    """A profile as others see it. Private ones answer 404 to everyone but the owner, so a handle never reveals that a person exists."""
    profile = services.find(handle)
    if profile is None or not services.can_view(request.user, profile):
        raise Http404
    response = _render(request, profile, owner_view=False)
    response["X-Robots-Tag"] = "noindex, nofollow"  # shared by link, never listed by search engines
    return response


@require_POST
@login_required
def visibility(request):
    """The owner chooses who sees the profile: only them, or anyone with the link."""
    try:
        profile = services.set_visibility(request.user, request.POST.get("visibility", ""))
    except ValueError:
        messages.error(request, _("Choose who can see your profile."))
        return redirect("profiles:me")
    if profile.visibility == PUBLIC:
        messages.success(request, _("Your profile is public: anyone with the link can see it."))
    else:
        messages.success(request, _("Your profile is private: only you can see it."))
    return redirect("profiles:me")
