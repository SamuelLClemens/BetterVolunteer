"""The page where a member lays out their profile (PV1c): accent colour, avatar pose, the order of the parts with any hidden from everyone else, and one pinned highlight. Each control is its own plain form (no JavaScript); every POST returns to its own part of the page."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST, require_safe

from apps.mascot import kit

from . import look, sections, services


def _own_view(user):
    """The member's own page as built for them: the badges they may pin."""
    return services.build(services.profile_for(user), sections.ALL)


@require_safe
@login_required
@never_cache
def page(request):
    profile = services.profile_for(request.user)
    hidden = look.hidden_keys(profile)
    order = look.ordered(profile)
    view = _own_view(request.user)
    context = {
        "profile": profile,
        "accent": look.accent_of(profile),
        "accents": list(look.ACCENTS.items()),
        "pose": profile.avatar_pose if profile.avatar_pose in kit.keys() else "",
        "poses": kit.keys(),
        "blocks": [
            {
                "block": block,
                "hidden": block.key in hidden,
                "first": at == 0,
                "last": at == len(order) - 1,
            }
            for at, block in enumerate(order)
        ],
        "pins": [(pin, pin.options(view)) for pin in look.PINS.values()],
        "pinned": f"{profile.pin_kind}:{profile.pin_ref}" if profile.pin_kind else "",
    }
    response = render(request, "profiles/look.html", context)
    response["X-Robots-Tag"] = "noindex, nofollow"
    return response


def _apply(request):
    """Carry out one choice; ValueError when it is not on offer. Returns the anchor to go back to."""
    user, post = request.user, request.POST
    do, key = post.get("do", ""), post.get("key", "")
    if do in ("up", "down"):
        look.move(user, key, -1 if do == "up" else 1)
        return f"block-{key}"
    if do in ("hide", "show"):
        look.set_hidden(user, key, do == "hide")
        return f"block-{key}"
    if do == "accent":
        look.set_accent(user, post.get("accent", ""))
        return "accent"
    if do == "avatar":
        look.set_avatar(user, post.get("pose", ""))
        return "avatar"
    if do == "pin":
        kind, _sep, ref = post.get("pin", "").partition(":")
        look.set_pin(user, kind, ref, _own_view(user))
        return "pin"
    raise ValueError(f"Unknown choice: {do!r}")


@require_POST
@login_required
def save(request):
    try:
        anchor = _apply(request)
    except ValueError:
        messages.error(request, _("That choice is not on offer. Nothing was changed."))
        anchor = ""
    else:
        messages.success(request, _("Saved."))
    target = reverse("profiles:look")
    return redirect(f"{target}#{anchor}" if anchor else target)
