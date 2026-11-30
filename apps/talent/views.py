"""Talent search's pages (TL1): the member's own page (the two flags, the parts each side sees, what reached them) and an organization's search with its message or invitation form. Every page answers 404 while its switch is off, none is ever indexed or cached, and there is no download of any kind."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import urlencode
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST, require_safe

from apps.core import markets
from apps.events import causes as cause_list
from apps.events import skills as skill_list
from apps.messaging import services as messaging
from apps.orgs import metros
from apps.professional import parts
from apps.quests import minors

from . import choices, config, contact, search


def _private(response):
    response["X-Robots-Tag"] = "noindex, nofollow, noarchive"
    return response


@require_safe
@login_required
@never_cache
def mine(request):
    """The member's own choices and what businesses and nonprofits sent them."""
    if not config.any_enabled():
        raise Http404
    context = {
        "row": choices.of(request.user),
        "employer_on": config.employer_search_enabled(),
        "nonprofit_on": config.nonprofit_search_enabled(),
        "parts": [(key, parts.LABELS[key], parts.HELP[key]) for key in parts.available()],
        "is_minor": minors.is_minor(request.user),
        "received": contact.received(request.user)[:50],
    }
    return _private(render(request, "talent/mine.html", context))


@require_POST
@login_required
def save(request):
    if not config.any_enabled():
        raise Http404
    data = request.POST
    choices.save(
        request.user,
        work=data.get("open_to_work") == "1",
        nonprofits=data.get("open_to_nonprofits") == "1",
        employer_parts=data.getlist("employer_parts"),
        nonprofit_parts=data.getlist("nonprofit_parts"),
        share_area=data.get("share_area") == "1",
        show_name=data.get("show_name") == "1",
    )
    messages.success(request, _("Saved. Your choices were updated."))
    return redirect("talent:mine")


def _searcher(request, slug):
    found = search.searcher(request.user, slug)
    if found is None or found[0].country != markets.of(request):
        raise Http404
    return found


@require_safe
@login_required
@never_cache
def find(request, slug):
    """An organization's search: the filters, one page of results, a form under each."""
    org, side = _searcher(request, slug)
    filters = search.Filters.read(request.GET, org.country)
    try:
        page = max(int(request.GET.get("page", "1")), 1)
    except ValueError:
        page = 1
    results, more = search.find(org, side, request.user, filters, page)
    query = {k: v for k, v in vars(filters).items() if v}
    context = {
        "org": org,
        "is_employer": side == config.EMPLOYER,
        "filters": filters,
        "results": results,
        "page": page,
        "next_query": urlencode({**query, "page": page + 1}) if more else "",
        "skills": skill_list.groups(),
        "causes": cause_list.choices(),
        "areas": metros.for_country(org.country),
        "may_write": messaging.may_send(request.user),
        "most": config.number(
            "employer_messages_per_day" if side == config.EMPLOYER else "invitations_per_week"
        ),
    }
    return _private(render(request, "talent/find.html", context))


@require_POST
@login_required
def write(request, slug):
    """Send a message (a business) or an invitation (a nonprofit) to one result."""
    org, side = _searcher(request, slug)
    back = reverse("talent:find", args=[slug])
    try:
        contact.send(
            request.user,
            org,
            side,
            request.POST.get("ref", ""),
            request.POST.get("body", ""),
            request.POST.get("role", ""),
        )
    except contact.Refused as problem:
        messages.error(request, str(problem))
    except contact.TooMany:
        if side == config.EMPLOYER:
            messages.error(request, _("Your organization has sent today's messages. Try tomorrow."))
        else:
            messages.error(request, _("This member has had this week's invitations. Try later."))
    except contact.NotFound:
        messages.error(request, _("That member cannot be reached now."))
    else:
        messages.success(request, _("Sent."))
    return redirect(back)
