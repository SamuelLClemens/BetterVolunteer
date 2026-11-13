"""Volunteer days anyone can see: the opportunities list, a day's page with join and leave, its .ics file and the calendar."""

from calendar import monthrange
from datetime import date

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

from . import calfilter, causes, ics, monthgrid, roles, schema, search, services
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


@require_safe
@csp_override(map_csp())
def opportunities(request):
    """Open volunteer days, soonest first, filtered by the query string; the map shows the same days."""
    market = markets.of(request)  # a visitor sees the days of their country version (slice L5a)
    found = search.run(request.GET, market)
    context = {
        "search": found,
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
    posting = schema.job_posting(event, url, org_url, site) if event.org.is_approved else None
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


def _calendar_links(month, chosen, mine, view, today, extra):
    """The links around the grid: other months (None past the ends), today, the view and the filter; each keeps the calendar filters (`extra`)."""
    first, last = monthgrid.allowed(today)
    return {
        "previous": monthgrid.query(monthgrid.shift(month, -1), None, mine, view, extra)
        if month > first
        else None,
        "next": monthgrid.query(monthgrid.shift(month, 1), None, mine, view, extra)
        if month < last
        else None,
        "today": monthgrid.query((today.year, today.month), None, mine, view, extra),
        "month_view": monthgrid.query(month, chosen, mine, extra=extra),
        "list_view": monthgrid.query(month, None, mine, "list", extra),
        "all": monthgrid.query(month, chosen, False, view, extra),
        "mine": monthgrid.query(month, chosen, True, view, extra),
        "clear": monthgrid.query(month, chosen, mine, view),
    }


@require_safe
def calendar(request):
    """A month of volunteer days as a grid (`?month=2026-11`) with a chosen date (`&day=2026-11-03`) listed beneath,
    or as a list (`&view=list`); signed-in people can switch to "Mine" (`&mine=1`)."""
    today = timezone.localdate()
    month = monthgrid.parse_month(request.GET.get("month", ""))
    day = monthgrid.parse_day(request.GET.get("day", ""))
    if month is None:
        month = (day.year, day.month) if day else (today.year, today.month)
    mine = request.GET.get("mine") == "1" and request.user.is_authenticated
    view = "list" if request.GET.get("view") == "list" else "month"
    market = markets.of(request)
    filters = calfilter.CalendarFilters(request.GET, market)
    extra = filters.query
    fitted = monthgrid.clamp(month, today)
    if fitted != month:  # outside the months the calendar opens: go to the nearest one
        return redirect(
            reverse("events:calendar") + monthgrid.query(fitted, None, mine, view, extra)
        )
    chosen = day if day and (day.year, day.month) == month else None
    context = {
        "view": view,
        "first": date(*month, 1),
        "only_mine": mine,
        "selected": chosen,
        "organisation": services.org_to_post_for(request.user),
        "nav": _calendar_links(month, chosen, mine, view, today, extra),
        "filters": filters,
        "kept": [  # the page's own place in the query string, which the filter form sends back
            ("month", f"{month[0]:04d}-{month[1]:02d}"),
            *([("day", chosen.isoformat())] if chosen else []),
            *([("view", "list")] if view == "list" else []),
            *([("mine", "1")] if mine else []),
        ],
        "relax": filters.relax(),
    }
    # days listed from organisations' own calendars (R1b): this market only, never in "Mine" or under a filter
    context["elsewhere"] = (
        []
        if mine or filters.narrowing
        else external.in_month(market, *month, only_date=chosen if view == "month" else None)
    )
    if view == "list":
        context["dates"] = sorted(
            filters.apply(
                services.days_between(
                    request.user,
                    date(*month, 1),
                    date(*month, monthrange(*month)[1]),
                    mine,
                    country=market,
                )
            ).items()
        )
    else:
        shown = monthgrid.weeks(month)
        found = filters.apply(
            services.days_between(request.user, shown[0][0], shown[-1][-1], mine, country=market)
        )
        rows = monthgrid.grid(month, found, today, chosen, mine, extra=extra)
        context |= {
            "headings": monthgrid.headings(),
            "weeks": rows,
            "month_count": sum(cell.count for row in rows for cell in row if cell.in_month),
            "selected_days": found.get(chosen, []),
        }
    return render(request, "events/calendar.html", context)
