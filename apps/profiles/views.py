"""Profile pages: the signed-in person's own profile with its audience choice, the profile as others see it (each section by its audience, 404 when the viewer may see none), the POST that changes who sees it, and the pages that add, replace and remove the photo and the banner (E1b)."""

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import AnonymousUser
from django.http import Http404
from django.shortcuts import redirect, render
from django.templatetags.static import static
from django.urls import reverse
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.csp import csp_override
from django.views.decorators.http import require_http_methods, require_POST, require_safe

from apps.audience import connections
from apps.media import encode

from . import (
    editor,
    linkedin,
    look,
    pictures,
    sections,
    services,
    shareconfig,
    skilllist,
    viewcount,
)
from .models import PUBLIC


def _summary(view):
    """The page's title and description from what `view` holds: a part the viewer may not see is left out."""
    title = _("%(name)s on Better Volunteer") % {"name": view.name or _("A Better Volunteer")}
    if view.standing and view.stats:
        description = _("%(level)s. Verified volunteer hours: %(hours)s.") % {
            "level": view.standing.level.display_name,
            "hours": view.stats.hours,
        }
    elif view.standing:
        description = f"{view.standing.level.display_name}."
    elif view.stats:
        description = _("Verified volunteer hours: %(hours)s") % {"hours": view.stats.hours}
    else:
        description = ""
    return title, description


def _og(request, view, public):
    """Text and picture for a link preview, from what a visitor may see (`view` is masked to `public`, the sections a visitor sees): never an email or a place. The picture is the generated card (C10b, while its switch is on and a visitor may see the level or the hours), else the member's photo while a visitor may see it, else the logo."""
    photo = pictures.shown(view.profile, AnonymousUser(), public).photo
    title, description = _summary(view)
    text = {"title": title, "description": description, "twitter": "summary"}
    if shareconfig.card_enabled() and public & {sections.LEVEL, sections.STATS}:
        card = reverse("profiles:card", kwargs={"handle": view.profile.handle})
        return text | {
            "image": request.build_absolute_uri(card),
            "width": 1200,
            "height": 630,
            "twitter": "summary_large_image",
            "alt": _("Better Volunteer: a level and verified volunteer hours"),
        }
    if photo is None:
        return text | {
            "image": request.build_absolute_uri(static("core/img/logo-interim.png")),
            "width": 200,  # the logo's size; the photo's is not stored, so none is claimed
            "height": 200,
            "alt": _("Better Volunteer logo"),
        }
    return text | {
        "image": request.build_absolute_uri(reverse("media:image", kwargs={"key": photo.key})),
        "width": None,
        "height": None,
        "alt": view.name or _("Profile photo"),
    }


def _card_preview(profile, public):
    """The address of the generated link-preview picture, or None while its switch is off or a visitor may see neither level nor hours (then the link shows the site's own picture)."""
    if shareconfig.card_enabled() and public & {sections.LEVEL, sections.STATS}:
        return reverse("profiles:card", kwargs={"handle": profile.handle})
    return None


def _render(request, profile, owner_view, found=None, extra=None):
    """The page for this viewer: only the sections they may see are built. On their own link the owner sees what a visitor sees when a visitor may open it, and everything otherwise. `extra` (the editor's context, PV1b) turns on edit mode; the owner's plain page carries the same chips for its summary, and another member's carries how they stand to the owner (the Ask to connect button)."""
    viewer = request.user
    is_owner = viewer.is_authenticated and viewer.pk == profile.user_id
    found = sections.items(profile) if found is None else found
    public = sections.visible(AnonymousUser(), profile, found)
    preview = is_owner and not owner_view and bool(public)
    shown = public if preview else sections.visible(viewer, profile, found)
    view = services.build(profile, shown)
    public_view = services.mask(view, public)
    title, description = _summary(view)
    share_url = request.build_absolute_uri(
        reverse("profiles:detail", kwargs={"handle": profile.handle})
    )
    context = {
        "view": view,
        "shown": shown,
        "title": title,
        "description": description,
        "og": _og(request, public_view, public) if public else None,
        "public_view": public_view,  # the share card: what the link shows a visitor
        "card_preview": _card_preview(profile, public),
        "visitors_see": bool(public),
        "reach": sections.reach(
            found
        ),  # the widest section: who besides the owner may open the page
        "profile": profile,
        # PV1c: the body in the member's order (each block only while its section is shown; the owner sees hidden ones marked), their colour, avatar pose and highlight
        "blocks": look.page_blocks(profile, shown, is_owner and not preview),
        "accent": look.accent_of(profile),
        "avatar": look.avatar_of(profile, shown),
        "built": look.built_of(profile, shown),
        "pinned": look.pinned(profile, view, shown),
        "standing": view.standing,
        "owner_view": owner_view,
        "is_owner": is_owner,
        "pictures": pictures.shown(profile, AnonymousUser() if preview else viewer, shown),
        "pictures_on": pictures.enabled(),
        "share_url": share_url,
        # C10b: the owner's Add to LinkedIn profile link, only for a page a visitor may open
        "linkedin_url": linkedin.add_to_profile(viewer, share_url) if is_owner and public else None,
    }
    if extra is not None:
        context |= extra | {"editing": True}
    elif owner_view:
        context |= editor.context_for(viewer, profile)
    elif viewer.is_authenticated and not is_owner:
        context["connect_state"] = connections.standing(viewer, profile.user)
        context["may_ask"] = True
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
    found = sections.items(profile) if profile is not None else None
    if profile is None or not services.can_view(request.user, profile, found):
        raise Http404
    response = _render(request, profile, owner_view=False, found=found)
    viewcount.record(
        request, profile.user_id
    )  # IM1: a daily total, no viewer kept; OFF until legal item 151a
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
    """The owner chooses who sees the whole profile at once: only them, or anyone with the link (C10). Since PV1b this also gives every part that audience as its own, so a part set earlier follows the choice too; one part at a time is the editor (editviews)."""
    try:
        chosen = request.POST.get("visibility", "")
        profile = services.set_visibility(request.user, chosen)
        editor.set_all(request.user, editor.PUBLIC if chosen == PUBLIC else editor.ONLY_ME)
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
