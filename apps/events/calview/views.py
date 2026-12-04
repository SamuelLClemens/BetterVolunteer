"""The calendar page (CG1): reads the address, loads one list of items for the window and hands each view what it draws. A plain GET page that works without JavaScript."""

from datetime import timedelta

from django.http import HttpResponseRedirect
from django.shortcuts import render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import patch_cache_control

from apps.core import markets
from apps.events import calfilter, causes, monthgrid, skills
from apps.events import services as event_services
from apps.nearme.find import query

from . import items, layout
from .params import Params


def _filters(params):
    """What the filter form and its chips need: the active filters with a link that drops each, and the address of the subscribe file for exactly these filters."""
    find = params.find
    names = [n for n in find.values() if n != "within"]
    chips = [
        (label, params.link(filters=params.without(name, *(["within"] if name == "near" else []))))
        for name, (label, _address) in zip(names, find.active_labels(), strict=True)
    ]
    code = (params.market or "").lower()
    feed = reverse("events:feed", kwargs={"code": code}) if code else ""
    if feed and find.narrowing:
        feed += "?" + find.canonical()
    return {
        "search_hidden": params.hidden("near", "within", "skill", "part", "length", "online"),
        "skills_all": [(k, skills.label(k), k in find.skill) for k in skills.keys()],
        "radii": find.radius_choices(),
        "parts": [(k, v) for k, v in calfilter.PARTS],
        "lengths": [(k, v) for k, v in calfilter.LENGTHS],
        "chips": chips,
        "feed": feed,
        "more_filters": reverse("nearme:find") + find.query(view=None, tab="opportunities"),
    }


def page(request):
    """The calendar in the view the address names (Month by default)."""
    market = markets.of(request)
    today = timezone.localdate()
    params = Params(request, market, today)
    if params.outside:
        return HttpResponseRedirect(reverse("events:calendar") + params.link(day=params.anchor))
    first, last = params.start, params.end
    window = (first, last)
    if params.view != "month":  # the mini-month needs its own month's dates too
        mini = monthgrid.weeks((params.anchor.year, params.anchor.month), market=market)
        window = (min(first, mini[0][0]), max(last, mini[-1][-1]))
    scope = query.Scope(market)
    grouped = items.load(params, request.user, scope, *window)
    context = {
        "p": params,
        "find": params.find,
        "view": params.view,
        "anchor": params.anchor,
        "first": first,
        "last": last,
        "nav": params.nav(),
        "views": params.views(),
        "causes_all": _causes(params),
        "headings": layout.headings(market),
        "empty": not any(
            grouped.get(first + timedelta(days=n)) for n in range((last - first).days + 1)
        ),
        "organisation": event_services.org_to_post_for(request.user),
        **_filters(params),
    }
    if params.view == "month":
        rows = layout.cells(
            (params.anchor.year, params.anchor.month), grouped, today, params.selected, market,
            lambda d: params.link(day=d, select=d) + "#day-panel",
        )  # fmt: skip
        context["weeks"] = rows
        context["selected"] = params.selected
        context["panel"] = grouped.get(params.selected, []) if params.selected else []
        context["selected_url"] = (
            params.link(view="day", day=params.selected) if params.selected else ""
        )
        context["month_count"] = sum(c.count for r in rows for c in r if c.in_month)
    else:
        context["mini"] = layout.mini(
            params.anchor, grouped, today, market, lambda d: params.link(day=d)
        )
        day_view = lambda d: params.link(view="day", day=d)  # noqa: E731
        if params.view == "agenda":
            context["groups"] = layout.agenda(first, last, grouped, day_view)
        else:
            context["grid"] = layout.grid(layout.day_list(first, last), grouped, today, day_view)
    response = render(request, "events/cal/page.html", context)
    patch_cache_control(response, private=True, no_store=True)
    return response


def _causes(params):
    """[(slug, label, checked)] for the legend and the cause filter."""
    chosen = set(params.find.cause)
    return [(slug, label, slug in chosen) for slug, label in causes.choices()]
