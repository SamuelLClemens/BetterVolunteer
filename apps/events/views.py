"""Volunteer days anyone can see: the opportunities list, a day's page with join and leave, its .ics file and the calendar."""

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

from apps.orgs import services as orgs
from apps.orgs.services import RuleError

from . import causes, ics, schema, search, services


def _day_or_404(request, pk):
    event = services.find(request.user, pk)
    if event is None:
        raise Http404
    return event


def _map_csp():
    """The site's policy, widened for this one page: the tile host may be fetched from (style, tiles, fonts, icons)."""
    csp = dict(settings.SECURE_CSP)
    for directive in ("connect-src", "img-src"):
        csp[directive] = [*csp[directive], settings.MAP_TILES_ORIGIN]
    return csp


@require_safe
@csp_override(_map_csp())
def opportunities(request):
    """Open volunteer days, soonest first, filtered by the query string; the map shows the same days."""
    context = {"search": search.run(request.GET), "map_style_url": settings.MAP_STYLE_URL}
    return render(request, "events/list.html", context)


@require_safe
def detail(request, pk):
    """One day: when and where, places left, and one primary action (join, leave, or log in to join)."""
    event = _day_or_404(request, pk)
    role = orgs.role_of(request.user, event.org)
    joined = services.signed_up(request.user, event)
    url = request.build_absolute_uri(event.get_absolute_url())
    org_url = request.build_absolute_uri(event.org.get_absolute_url())
    posting = schema.job_posting(event, url, org_url) if event.org.is_approved else None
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
    }
    return render(request, "events/detail.html", context)


@require_POST
def join(request, pk):
    """Sign up the signed-in person; a visitor is sent to log in and returns to the day's page."""
    event = _day_or_404(request, pk)
    if not request.user.is_authenticated:
        return redirect(
            f"{reverse('accounts:login')}?{urlencode({'next': event.get_absolute_url()})}"
        )
    try:
        services.join(request.user, event)
    except RuleError as error:
        messages.error(request, str(error))
    else:
        messages.success(
            request, _("You are signed up. Add the day to your calendar so you do not miss it.")
        )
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
    body = ics.build(event, url, request.get_host().split(":")[0])
    response = HttpResponse(body, content_type="text/calendar; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="volunteer-day-{event.pk}.ics"'
    return response


def _month(text):
    """(year, month) from `?month=2026-11`, or the current month for anything else."""
    try:
        year, month = (int(part) for part in text.split("-"))
        date(year, month, 1)
        if 2000 <= year <= 2100:
            return year, month
    except (ValueError, AttributeError):
        pass
    today = date.today()
    return today.year, today.month


def _shift(year, month, step):
    index = year * 12 + month - 1 + step
    return f"{index // 12:04d}-{index % 12 + 1:02d}"


@require_safe
def calendar(request):
    """Volunteer days by date for one month (`?month=`); signed-in people can switch to "Mine" (`?mine=1`)."""
    year, month = _month(request.GET.get("month", ""))
    only_mine = request.GET.get("mine") == "1" and request.user.is_authenticated
    context = {
        "dates": services.month_days(request.user, year, month, only_mine),
        "first": date(year, month, 1),
        "only_mine": only_mine,
        "previous": _shift(year, month, -1),
        "next": _shift(year, month, 1),
        "month": f"{year:04d}-{month:02d}",
    }
    return render(request, "events/calendar.html", context)
