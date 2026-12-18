"""Volunteer days anyone can see: the opportunities list, a day's page with join and leave, its .ics file and the old calendar address (it redirects to Find)."""

from django.conf import settings
from django.contrib import messages
from django.http import Http404, HttpResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import urlencode
from django.utils.translation import gettext as _
from django.views.decorators.csp import csp_override
from django.views.decorators.http import require_POST, require_safe

from apps.core import markets
from apps.external import services as external
from apps.orgs import services as orgs
from apps.orgs.services import RuleError
from apps.volunteers import waiting

from . import causes, ics, roles, schema, search, services
from .calview import views as calview
from .models import Role


def _day_or_404(request, pk):
    event = services.find(request.user, pk)
    if event is None:
        raise Http404
    return event


def map_csp():
    """The site's policy, widened for this one page: the tile host may be fetched from (style, tiles, fonts, icons)."""
    csp = dict(settings.SECURE_CSP)
    for directive in ("connect-src", "img-src"):
        csp[directive] = [*csp[directive], settings.MAP_TILES_ORIGIN]
    return csp


def _joined_ids(user):
    """The ids of the days this person signed up for (none for a visitor), in one query for the whole list."""
    return set(user.signups.values_list("event_id", flat=True)) if user.is_authenticated else set()


@require_safe
@csp_override(map_csp())
def opportunities(request):
    """Open volunteer days, soonest first, filtered by the query string; the map shows the same days."""
    market = markets.of(request)  # a visitor sees the days of their country version (slice L5a)
    found = search.run(request.GET, market)
    context = {
        "search": found,
        "joined_ids": _joined_ids(
            request.user
        ),  # the card's Join shortcut skips days already joined
        "map_style_url": settings.MAP_STYLE_URL,
        # days listed from organisations' own calendars (R1b): this market only, and only when no filter is in use
        "elsewhere": [] if found.active else external.upcoming(market),
    }
    return render(request, "events/list.html", context)


@require_safe
def detail(request, pk):
    """One day: when and where, places left, and one primary action (join, leave, or log in to join)."""
    event = _day_or_404(request, pk)
    role = orgs.role_of(request.user, event.org)
    joined = services.signed_up(request.user, event)
    url = request.build_absolute_uri(event.get_absolute_url())
    org_url = request.build_absolute_uri(event.org.get_absolute_url())
    site = roles.site_visible(request.user, event)
    posting = schema.event_data(event, url, org_url, site) if event.org.is_approved else None
    here = event.get_absolute_url()
    context = {
        "event": event,
        "role": role,
        "joined": joined,
        "can_leave": joined and event.starts_at > timezone.now(),
        "can_manage": role is not None and services.runs_days(event.org),
        "open": not event.is_cancelled and not event.has_ended,
        "ready_to_join": request.GET.get("join") == "1" and not joined,
        "login_url": f"{reverse('accounts:login')}?{urlencode({'next': f'{here}?join=1'})}",
        "causes": [(slug, causes.label(slug)) for slug in event.cause_slugs if causes.valid(slug)],
        "posting": schema.as_script(posting) if posting else None,
        "site": site,
        "rows": roles.rows_for(request.user, event),
        "wait": waiting.state(request.user, event),
    }
    return render(request, "events/detail.html", context)


def _role(request):
    """The role the person chose, as an object with the key `pk` (a bad or missing choice is refused by the rule)."""
    chosen = request.POST.get("role", "")
    return Role(pk=int(chosen) if chosen.isdigit() else 0)


@require_POST
def join(request, pk):
    """Sign up the signed-in person; a visitor is sent to log in and returns to the day's page."""
    event = _day_or_404(request, pk)
    if not request.user.is_authenticated:
        return redirect(
            f"{reverse('accounts:login')}?{urlencode({'next': event.get_absolute_url()})}"
        )
    try:
        if event.roles.exists():
            result = roles.join_role(request.user, event, _role(request))
        else:
            services.join(request.user, event)
            result = "joined"
    except RuleError as error:
        messages.error(request, str(error))
    else:
        messages.success(request, roles.JOIN_MESSAGES[result]())
    return redirect(event)


@require_POST
def leave(request, pk):
    event = _day_or_404(request, pk)
    if not request.user.is_authenticated:
        return redirect(
            f"{reverse('accounts:login')}?{urlencode({'next': event.get_absolute_url()})}"
        )
    try:
        services.leave(request.user, event)
    except RuleError as error:
        messages.error(request, str(error))
    else:
        messages.success(request, _("You left this volunteer day."))
    return redirect(event)


@require_safe
def ics_file(request, pk):
    """The day as a calendar file; open to everyone who can see the day (the same words as its page)."""
    event = _day_or_404(request, pk)
    url = request.build_absolute_uri(event.get_absolute_url())
    site = roles.site_visible(request.user, event)
    body = ics.build(event, url, request.get_host().split(":")[0], site)
    response = HttpResponse(body, content_type="text/calendar; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="volunteer-day-{event.pk}.ics"'
    return response


@require_safe
def calendar(request):
    """The calendar (CG1): Month, Week, Day and Agenda at this address. `view=list` keeps its old answer (FD1): 301 to the list of the Find page, with every other parameter kept."""
    if request.GET.get("view") != "list":
        return calview.page(request)
    query = request.GET.copy()
    query["tab"] = "opportunities"
    if query.get("view") == "list":
        query.pop("view")
    else:
        query["view"] = "month"
    return redirect(f"{reverse('nearme:find')}?{query.urlencode()}", permanent=True)
