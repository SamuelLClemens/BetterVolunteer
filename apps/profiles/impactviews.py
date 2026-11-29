"""The Impact page and Year in volunteering (IM1): the member's own page, signed in only, never cached or indexed. Each answers 404 while `panel_enabled` is off, and for a minor (once an age band exists); the quests switch does not matter."""

from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe

from apps.core import markets
from apps.quests import minors

from . import impact, impactconfig, impactyear


def _gate(request):
    if not impactconfig.panel_enabled() or minors.is_minor(request.user):
        raise Http404


def _page(response):
    response["X-Robots-Tag"] = "noindex, nofollow"
    return response


@require_safe
@login_required
@never_cache
def index(request):
    """The Impact panel on a page of its own: where the monthly email leads."""
    _gate(request)
    found = impact.build(request.user, country=markets.of(request))
    return _page(render(request, "profiles/impact.html", {"impact": found}))


@require_safe
@login_required
@never_cache
def year(request, year=None):
    """Year in volunteering: the current year to date, or an earlier one the member has hours in."""
    _gate(request)
    today = timezone.localdate()
    chosen = year or today.year
    if not 2000 <= chosen <= today.year:
        raise Http404
    found = impactyear.build(request.user, chosen)
    context = {
        "year": found,
        "so_far": chosen == today.year,
        "other_years": [y for y in impactyear.years_with_hours(request.user) if y != chosen],
    }
    return _page(render(request, "profiles/year.html", context))
