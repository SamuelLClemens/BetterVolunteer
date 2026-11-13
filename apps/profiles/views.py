"""Profile pages: the signed-in person's own profile with its visibility choice, the profile as others see it (404 unless the owner made it public), the POST that changes who sees it, and the pages that add, replace and remove the photo and the banner (E1b)."""

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import redirect, render
from django.templatetags.static import static
from django.urls import reverse
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.csp import csp_override
from django.views.decorators.http import require_http_methods, require_POST, require_safe

from apps.media import encode

from . import pictures, services, skilllist
from .models import PUBLIC


def _og(request, view):
    """Text and picture for a link preview: the name, the level and the verified hours, never an email or a place. The picture is the member's photo only while anyone could see it (a public profile, the photo not hidden); otherwise the logo."""
    photo = pictures.public_photo(view.profile)
    text = {
        "title": _("%(name)s on Better Volunteer") % {"name": view.name or _("A Better Volunteer")},
        "description": _("%(level)s. Verified volunteer hours: %(hours)s.")
        % {"level": view.standing.level.display_name, "hours": view.stats.hours},
    }
    if photo is None:
        return text | {
            "image": request.build_absolute_uri(static("core/img/logo-interim.png")),
            "size": 200,  # the logo's size; the photo's is not stored, so none is claimed
            "alt": _("Better Volunteer logo"),
        }
    return text | {
        "image": request.build_absolute_uri(reverse("media:image", kwargs={"key": photo.key})),
        "size": None,
        "alt": view.name or _("Profile photo"),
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
        "pictures": pictures.shown(profile, request.user),
        "pictures_on": pictures.enabled(),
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
def skills(request):
    """The owner declares their skills and chooses whether to be told about roles that ask for them."""
    skilllist.save(request.user, request.POST.getlist("skills"), request.POST.get("alerts") == "1")
    messages.success(request, _("Your skills were saved."))
    return redirect("profiles:me")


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


def crop_csp():
    """The site's policy, widened for the crop pages only: a picture just chosen is previewed from a `blob:` address made in the browser. No other page, and no host, gets this."""
    csp = dict(settings.SECURE_CSP)
    csp["img-src"] = [*csp["img-src"], "blob:"]
    return csp


@require_http_methods(["GET", "POST"])
@login_required
@never_cache
@csp_override(crop_csp())
def picture(request, kind):
    """Choose a file for the photo or the banner and cut it to the shape. Without JavaScript the server cuts the centre; with it the member picks the area and the server checks it. 404 where images are off."""
    if not pictures.enabled():
        raise Http404
    problem = ""
    if request.method == "POST":
        upload = request.FILES.get("picture")
        if upload is None:
            problem = _("Choose a picture first.")
        else:
            try:
                pictures.set_picture(request.user, kind, upload, request.POST)
            except encode.ImageError as error:
                problem = str(error)
            else:
                messages.success(request, _("Your picture was saved."))
                return redirect("profiles:me")
    profile = services.profile_for(request.user)
    context = {
        "kind": kind,
        "profile": profile,
        "current": getattr(pictures.shown(profile, request.user), kind),
        "problem": problem,
        "max_bytes": encode.MAX_BYTES,
        "max_mb": encode.MAX_BYTES // (1024 * 1024),
        "spec": pictures.SPECS[kind],
    }
    return render(request, "profiles/picture.html", context, status=400 if problem else 200)


@require_POST
@login_required
def remove_picture(request, kind):
    """Take the photo or the banner away; initials come back. Asks nothing twice: it only deletes the member's own picture, and the page says so."""
    if not pictures.enabled():
        raise Http404
    if pictures.remove_picture(request.user, kind):
        messages.success(request, _("Your picture was removed."))
    return redirect("profiles:me")
