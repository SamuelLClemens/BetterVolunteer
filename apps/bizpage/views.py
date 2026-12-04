"""The pages of slices BZ1 and BZ3: the directory of businesses that give back, the team's logo and banner page, the printable window sticker and the growth numbers as a CSV. Each answers 404 while its own switch in data/business_page.json is off."""

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.http import Http404, HttpResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views.decorators.http import require_http_methods, require_safe

from apps.core import markets
from apps.media.services import ImageError
from apps.orgs import services as orgs
from apps.orgs.access import manage

from . import config, csvfile, directory, pictures, public, sticker

ACTIONS = {  # the form button's value: the kind it changes and whether it removes
    "logo": (pictures.LOGO, False),
    "banner": (pictures.BANNER, False),
    "remove_logo": (pictures.LOGO, True),
    "remove_banner": (pictures.BANNER, True),
}


@require_safe
def give_back(request):
    """The directory: the visitor's country only (M1), grouped by metro; `?metro=` picks one."""
    if not config.settings().directory_enabled:
        raise Http404
    found = directory.build(markets.of(request), request.GET.get("metro", ""))
    return render(request, "bizpage/directory.html", {"found": found})


def _look(request, org, kind, remove, upload):
    """One change to a logo or banner, as a sentence for the team."""
    if remove:
        pictures.remove(org, kind)
        return messages.success, _("The picture was removed.")
    if request.POST.get("rights") != "on":
        return messages.error, _("Tick the box to say you have the right to show this picture.")
    if upload is None:
        return messages.error, _("Choose a picture first.")
    try:
        pictures.replace(request.user, org, kind, upload)
    except ImageError as error:  # a bad file, or images are off here: the sentence is already plain
        return messages.error, str(error)
    return messages.success, _("Your picture is saved.")


@require_http_methods(["GET", "POST"])
@manage
def look(request, org, mine):
    """The team's logo and banner: owners and admins add, replace or remove; the rest of the team reads."""
    if org.kind != "business" or not config.settings().images_enabled:
        raise Http404
    can_edit = orgs.may_edit(mine.role)
    if request.method == "POST":
        if not can_edit:
            raise PermissionDenied
        choice = ACTIONS.get(request.POST.get("action", ""))
        if choice is None:
            messages.error(request, _("Choose what to change first."))
        else:
            kind, remove = choice
            show, text = _look(
                request, org, kind, remove, request.FILES.get(request.POST["action"])
            )
            show(request, text)
        return redirect("bizpage:look", org=org.slug)
    mine_now = {"logo": org.logo, "banner": org.banner}
    seen = {  # a picture shows in the preview once it is fetchable: after approval, or to the member who added it
        name: image
        for name, image in mine_now.items()
        if image is not None
        and image.removed is None
        and (org.is_approved or image.owner_id == request.user.pk)
    }
    return render(request, "bizpage/look.html", {"org": org, "can_edit": can_edit, "seen": seen})


@require_safe
@manage
def window(request, org, mine):
    """The printable window sticker: the team of an approved business with a live pledge reads it; the page says what is missing otherwise."""
    if org.kind != "business" or not config.settings().sticker_enabled:
        raise Http404
    why = sticker.blocker(org)
    context = {"org": org, "why": why, "sticker": None if why else sticker.build(request, org)}
    return render(request, "bizpage/sticker.html", context)


@require_safe
@manage
def growth_csv(request, org, mine):
    """The growth numbers as a CSV for an owner or admin of an approved business: the figures the page shows, each under the floor of 10 people."""
    if org.kind != "business" or not org.is_approved or not config.settings().growth_enabled:
        raise Http404
    if not orgs.may_edit(mine.role):
        raise PermissionDenied  # owner and admin only (items 173b and 179b, owner 2026-12-04)
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    name = f"growth-{org.slug}-{timezone.localdate().isoformat()}.csv"
    response["Content-Disposition"] = f'attachment; filename="{name}"'
    csvfile.write(response, org, public.growth_report(org))
    return response
