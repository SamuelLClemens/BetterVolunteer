"""The avatar builder page (AV1): the member's own, signed in, noindex. One plain form with five choices (skin tone, hair, face, accessories, background); a save with any name that is not in the manifest changes nothing."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST, require_safe

from . import avatar, look, services

TITLES = {
    "skin": gettext_lazy("Skin tone"),
    "hair": gettext_lazy("Hair"),
    "face": gettext_lazy("Face"),
    "accessories": gettext_lazy("Accessories"),
    "background": gettext_lazy("Background"),
}


@require_safe
@login_required
@never_cache
def page(request):
    profile = services.profile_for(request.user)
    current = avatar.clean(profile.avatar) or {}
    rows = [
        {
            "key": key,
            "title": TITLES[key],
            "choices": [
                (name, label, current.get(key, shown[0][0]) == name) for name, label in shown
            ],
        }
        for key, shown in avatar.options().items()
    ]
    context = {"rows": rows, "built": avatar.render(profile.avatar), "has_avatar": bool(current)}
    response = render(request, "profiles/avatar.html", context)
    response["X-Robots-Tag"] = "noindex, nofollow"
    return response


@require_POST
@login_required
def save(request):
    try:
        look.set_built(request.user, request.POST)
    except ValueError:
        messages.error(request, _("That choice is not on offer. Nothing was changed."))
    else:
        messages.success(request, _("Saved."))
    return redirect(reverse("profiles:avatar"))
