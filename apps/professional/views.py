"""The professional side's pages (G11): the member's own page where they build it (each part with its audience, the record links), a member's page as others may read it (404 when nothing is shared), and the record link (404 for every reason it may not open)."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST, require_safe

from apps.audience import lists
from apps.audience.models import CHOSEN
from apps.audience.services import choices_for
from apps.profiles import sections, services
from apps.quests import minors

from . import access, config, links, parts, record


def _need_page():
    if not config.page_enabled():
        raise Http404


def _noindex(response):
    response["X-Robots-Tag"] = "noindex, nofollow, noarchive"
    return response


def _manage_context(request, extra=None):
    from apps.profiles import editor  # noqa: PLC0415 (the editor's wording, shared)

    user = request.user
    owned = lists.lists_of(user)
    shown = access.chips(user, owned)
    show = record.build(user, parts.available(), name=user.display_name.strip())
    return {
        "chips": {chip.key: chip for chip in shown},
        "record": show,
        "choices": [(c, label, editor.HELP[c]) for c, label in choices_for(user)],
        "my_lists": owned,
        "parts": [(key, parts.LABELS[key], parts.HELP[key]) for key in parts.available()],
        "links_on": config.record_link_enabled(),
        "is_minor": minors.is_minor(user),
        "live_links": links.live(user) if config.record_link_enabled() else [],
        "max_days": config.number("link_max_days"),
        "default_days": config.number("link_default_days"),
        "most_links": config.number("links_per_member"),
        "viewing_on": config.view_enabled(),
        **(extra or {}),
    }


@require_safe
@login_required
@never_cache
def manage(request):
    """The member's own professional page: everything they could show, each part with its audience, and their record links."""
    _need_page()
    return _noindex(render(request, "professional/manage.html", _manage_context(request)))


@require_POST
@login_required
def part(request):
    """Set who sees one professional part."""
    _need_page()
    key = request.POST.get("key", "")
    chosen = request.POST.get("audience", "")
    chosen_lists = request.POST.getlist("lists") if chosen == CHOSEN else []
    if key not in parts.available():
        messages.error(request, _("Choose who can see this part."))
        return redirect("professional:manage")
    try:
        access.set_part(request.user, key, chosen, chosen_lists)
    except ValueError:
        messages.error(request, _("That audience is not one you can choose for this part."))
    else:
        messages.success(
            request, _("Saved. Who sees %(part)s was updated.") % {"part": parts.LABELS[key]}
        )
    return redirect(f"{reverse('professional:manage')}#part-{key}")


@require_POST
@login_required
@never_cache
def new_link(request):
    """Make a record link. The address is shown once, in this answer: only a hash of it is kept."""
    _need_page()
    try:
        days = int(request.POST.get("days", ""))
    except ValueError:
        days = 0
    try:
        link, token = links.create(
            request.user,
            request.POST.getlist("parts"),
            days,
            show_name=request.POST.get("show_name") == "1",
            note=request.POST.get("note", ""),
        )
    except links.Refused as problem:
        messages.error(request, str(problem))
        return redirect("professional:manage")
    address = request.build_absolute_uri(reverse("professional:shared", args=[token]))
    context = _manage_context(request, {"made": link, "address": address})
    return _noindex(render(request, "professional/manage.html", context))


@require_POST
@login_required
def revoke_link(request, pk):
    """End one of the member's own links now."""
    _need_page()
    if links.revoke(request.user, pk):
        messages.success(request, _("The link was revoked. It no longer opens."))
    return redirect("professional:manage")


@require_safe
@never_cache
def member(request, handle):
    """A member's professional page as the viewer may read it. Anything else answers 404, so a handle never shows that a person exists."""
    if not config.page_enabled():
        raise Http404
    profile = services.find(handle)
    if profile is None:
        raise Http404
    shown = access.page_for(request.user, profile.user)
    if not shown:
        raise Http404
    name = ""
    if sections.NAME in sections.visible(request.user, profile):
        name = profile.user.display_name.strip()
    context = {"record": record.build(profile.user, shown, name=name), "handle": handle}
    return _noindex(render(request, "professional/member.html", context))


@require_safe
@never_cache
def shared(request, token):
    """A record link. Unknown, expired, revoked, withdrawn and a minor's link, and any link while the switch is off, all answer the same 404."""
    link = links.resolve(token)
    if link is None:
        raise Http404
    name = link.user.display_name.strip() if link.show_name else ""
    context = {"record": record.build(link.user, link.parts, name=name), "link": link}
    response = _noindex(render(request, "professional/record.html", context))
    response["Referrer-Policy"] = "no-referrer"
    return response
