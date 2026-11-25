"""Profile extras of slice NP1: an owner-written public contact and an owner-uploaded banner, both behind `data/org_profile.json` (DRAFT, OFF; legal item 66). A file that cannot be read means OFF."""

import json
import logging
from functools import cache
from pathlib import Path

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.translation import gettext as _
from django.views.decorators.http import require_http_methods

from apps.media import services as media
from apps.media.encode import ImageError

from . import services
from .access import manage

logger = logging.getLogger(__name__)
SOURCE = Path(__file__).resolve().parent.parent.parent / "data" / "org_profile.json"
KIND = "org_cover"  # the banner is the same wide picture the page already knows as a cover


@cache
def enabled():
    try:
        return bool(json.loads(SOURCE.read_text(encoding="utf-8"))["enabled"])
    except (OSError, ValueError, TypeError, KeyError):
        logger.warning(
            "data/org_profile.json cannot be read: profile extras stay off", exc_info=True
        )
        return False


def contact_open(org):
    """Whether the team may write public contact lines for this organisation: a nonprofit while NP1's switch is on, a business while BZ1's `contact_enabled` is (legal items 66 and 164)."""
    if org.kind == "business":
        from apps.bizpage import config  # noqa: PLC0415  (bizpage reads orgs: imported when a form is built)

        return config.settings().contact_enabled
    return enabled()


def public(org):
    """What the public page shows from the extras: the contact lines and the banner address, or None while the switch is off or the page is not approved."""
    if not enabled() or not org.is_approved or org.kind != "nonprofit":
        return None
    banner = org.banner
    return {
        "email": org.contact_email,
        "phone": org.contact_phone,
        "banner": reverse("media:image", args=[banner.key])
        if banner is not None and banner.key and banner.removed is None
        else "",
    }


def banner_can_fetch(image):
    """Anyone may fetch a banner while its nonprofit is approved and the switch is on (the owner of the image always may, by the media rules)."""
    from .models import Organization  # noqa: PLC0415

    return enabled() and Organization.objects.filter(banner=image, status="approved").exists()


@require_http_methods(["GET", "POST"])
@manage
def banner(request, org, mine):
    """The team adds, replaces or removes the banner of its public page (owners and admins)."""
    if not enabled() or org.kind != "nonprofit":
        raise Http404
    can_edit = services.may_edit(mine.role)
    if request.method == "POST":
        if not can_edit:
            raise PermissionDenied
        old = org.banner
        if request.POST.get("action") == "remove":
            org.banner = None
            org.save(update_fields=["banner"])
            if old is not None:
                media.remove(old)
            messages.success(request, _("The banner was removed."))
            return redirect("orgs:banner", org=org.slug)
        upload = request.FILES.get("banner")
        if upload is None:
            messages.error(request, _("Choose a picture first."))
            return redirect("orgs:banner", org=org.slug)
        try:
            fresh = media.accept(request.user, upload, KIND)
        except (ImageError, media.Unavailable) as error:
            messages.error(request, str(error))
            return redirect("orgs:banner", org=org.slug)
        org.banner = fresh
        org.save(update_fields=["banner"])
        if old is not None:
            media.remove(old)
        messages.success(request, _("Your banner is saved."))
        return redirect("orgs:banner", org=org.slug)
    shown = org.banner is not None and org.banner.removed is None
    return render(request, "orgs/banner.html", {"org": org, "can_edit": can_edit, "shown": shown})
