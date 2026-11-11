"""The owner's controls over what was imported about their nonprofit (R3): replace the logo or cover with their own picture, remove the pictures copied from the website, or withdraw everything imported. Owner edits always win; nothing here deletes the owner's own words."""

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.shortcuts import redirect, render
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views.decorators.http import require_http_methods

from apps.media import services as media
from apps.media.encode import ImageError

from . import services
from .access import manage
from .enrich import show
from .enrich.run import KEPT
from .models import Enrichment

SLOTS = ("logo", "cover")


def claim_key(org):
    """(country, number) of a matched claim, or None: only a nonprofit the register matched has a row to control."""
    claim = getattr(org, "registry_claim", None)
    if claim is None or claim.state != "matched" or org.kind != "nonprofit":
        return None
    return claim.country, claim.identifier


def _replace(request, row, slot):
    upload = request.FILES.get(slot)
    if upload is None:
        messages.error(request, _("Choose a picture first."))
        return
    try:
        fresh = media.accept(request.user, upload, f"org_{slot}")
    except (ImageError, media.Unavailable) as error:
        messages.error(request, str(error))
        return
    old = getattr(row, slot)
    setattr(row, slot, fresh)
    row.images_from = "" if not (row.logo_id and row.cover_id) else row.images_from
    row.save()
    if old is not None:
        media.remove(old)
    messages.success(request, _("Your picture is saved."))


@require_http_methods(["GET", "POST"])
@manage
def imported(request, org, mine):
    """Replace, remove or withdraw what was copied in about this nonprofit."""
    key = claim_key(org)
    if key is None:
        raise Http404
    can_edit = services.may_edit(mine.role)
    row = (
        Enrichment.objects.filter(country=key[0], identifier=key[1])
        .select_related("logo", "cover")
        .first()
    )
    if request.method == "POST":
        if not can_edit:
            raise PermissionDenied
        row = row or Enrichment(
            country=key[0], identifier=key[1], fetched_at=timezone.now(), sources="owner"
        )
        action = request.POST.get("action", "")
        if action in ("logo", "cover"):
            row.save() if row.pk is None else None
            _replace(request, row, action)
        elif action == "remove_images":
            old = [row.logo, row.cover]
            row.logo = row.cover = None
            row.images_from = KEPT  # never fetched again
            row.save()
            for image in old:
                if image is not None:
                    media.remove(image)
            messages.success(request, _("The pictures were removed."))
        elif action in ("hide", "show"):
            row.hidden = action == "hide"
            row.save()
            messages.success(request, _("Saved."))
        return redirect("orgs:imported", org=org.slug)
    context = {
        "org": org,
        "can_edit": can_edit,
        "row": row,
        "rich": show.view(row, org=org) if row else None,
    }
    return render(request, "orgs/imported.html", context)
