"""The Find page and the saved-search pages (FD1). `/find/` is a plain GET page that works without JavaScript, shows the visitor's market only (M1 and CS1), and never receives, stores or logs a position: the browser's own position only reorders the cards inside the page (near.js)."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404, HttpResponseRedirect
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache, patch_cache_control
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods, require_POST, require_safe

from apps.core import country, markets
from apps.events import services as event_services
from apps.external import services as external
from apps.jobs import config as jobs_config
from apps.nearme import config as nearme_config
from apps.orgs.services import RuleError
from apps.rewards.models import Pledge

from . import cards, counts, month, options, query, rescue, saved
from . import tabs as other_tabs
from .filters import Find


def _available(market):
    """The tabs this visitor's market can fill: Nonprofits while near-me is on, Perks once a business pledged."""
    keep = {"opportunities"}
    if nearme_config.enabled():
        keep.add("nonprofits")
    if Pledge.objects.filter(
        ended_at__isnull=True, org__status="approved", org__country=market
    ).exists():
        keep.add("perks")
    return keep


def _tab_links(find, keep):
    links = [
        (key, label, find.query(tab=key, view=None, page=None), key == find.tab)
        for key, label in options.TABS
        if key in keep
    ]
    if jobs_config.enabled():  # Jobs is a page of its own, linked only while J1's switch is on
        away = {
            "cause": find.cause,
            "place": find.typed,
            "radius": find.within if find.near_on else "",
        }
        links.append(("jobs", _("Jobs"), reverse("jobs:list") + other_tabs.jobs_query(away), False))
    return links


@require_safe
def index(request):
    """Opportunities, nonprofits or Perks, narrowed by the filters in the address."""
    market = markets.of(request)
    find = Find(request.GET, market)
    keep = _available(market)
    if find.tab not in keep:
        find.tab = "opportunities"
    context = {
        "find": find,
        "market": market,
        "tab_links": _tab_links(find, keep),
        "unit": find.unit,
        "radius_km": find.radius_km,
        "saved_on": saved.enabled(),
        "rest_from": country.rest(market).from_hour if find.dow == "rest" else None,
    }
    if find.tab == "opportunities":
        done = _opportunities(request, find, context)
        if done is not None:
            return done
    else:
        other_tabs.fill(find, context)
    response = render(request, "find/index.html", context)
    patch_cache_control(response, private=True, no_store=True)
    return response


def _opportunities(request, find, context):
    scope = query.Scope(find.market)
    if find.view == "month":
        extra, go = month.context(request, find, scope)
        if go:
            return HttpResponseRedirect(reverse("nearme:find") + go)
        context |= extra
        context["kept"] = [("tab", "opportunities"), ("view", "month")] + [
            (name, request.GET[name]) for name in ("month", "day", "mine") if name in request.GET
        ]
        context["elsewhere"] = (
            []
            if find.narrowing or extra["only_mine"]
            else external.in_month(
                find.market, extra["first"].year, extra["first"].month,
                only_date=extra["selected"],
            )
        )  # fmt: skip
    else:
        page = cards.build(find, scope, request.user)
        context["page"] = page
        context["kept"] = [("tab", "opportunities")]
        context["elsewhere"] = [] if find.narrowing else external.upcoming(find.market)
        # Nothing posted here yet but real days listed elsewhere: those lead, so the page does not open on "0".
        context["elsewhere_first"] = (
            bool(context["elsewhere"]) and not page.total and not find.place
        )
        if page.page < page.pages:
            context["next"] = find.query(page=str(page.page + 1))
        if page.page > 1:
            context["previous"] = find.query(page=str(page.page - 1))
    with_skills = counts.skills_shown(find.market)
    context["facets"] = counts.facets(find, scope, with_skills)
    context["with_skills"] = with_skills
    context["organisation"] = event_services.org_to_post_for(request.user)
    if find.view == "list" and not context["page"].cards:
        context["rescue"] = rescue.build(find, scope, request.user, context["facets"]["online"])
    context["mine_searches"] = (
        saved.mine(request.user, find.market).count() if request.user.is_authenticated else 0
    )
    return None


@require_POST
def save(request):
    """Save the filters in the form as a search the member hears about (POST, signed in)."""
    market = markets.of(request)
    if not request.user.is_authenticated:
        return redirect(f"{reverse('accounts:login')}?next={reverse('nearme:find')}")
    find = Find(request.POST, market)
    try:
        saved.save(request.user, market, find, request.POST.get("cadence", "weekly"))
    except RuleError as error:
        messages.error(request, str(error))
    else:
        messages.success(request, _("Saved. We will email you when something new matches."))
    return redirect("nearme:find_mine")


@require_safe
@never_cache
def open_saved(request, token):
    """The saved search's results; the link in every digest email."""
    found = saved.by_token(token)
    if found is None or found.country in markets.others():
        raise Http404
    response = redirect(reverse("nearme:find") + saved.address(found))
    response["X-Robots-Tag"] = "noindex, nofollow"
    return response


@csrf_exempt  # the digest email's List-Unsubscribe-Post sends no cookie or token: the long random link is the proof
@require_http_methods(["GET", "HEAD", "POST"])
@never_cache
def stop(request, token):
    """One click stops a saved search. A GET asks (a mail scanner opening the link must not stop it), a POST stops."""
    found = saved.by_token(token)
    if found is None or found.country in markets.others():
        raise Http404
    done = request.method == "POST"
    if done:
        saved.stop(found)
    response = render(
        request, "find/stop.html", {"search": found, "done": done or not found.active}
    )
    response["X-Robots-Tag"] = "noindex, nofollow"
    return response


@login_required
@never_cache
@require_http_methods(["GET", "HEAD", "POST"])
def searches(request):
    """The member's saved searches in this market; each can be switched, changed to daily or weekly, or removed."""
    market = markets.of(request)
    rows = saved.mine(request.user, market)
    if request.method == "POST":
        one = rows.filter(pk=request.POST.get("id", "0") or 0).first()
        if one is None:
            raise Http404
        saved.change(one, request.POST.get("action", ""), request.POST.get("cadence", ""))
        return redirect("nearme:find_mine")
    shown = [(row, reverse("nearme:find") + saved.address(row)) for row in rows]
    return render(request, "find/searches.html", {"shown": shown, "market": market})
