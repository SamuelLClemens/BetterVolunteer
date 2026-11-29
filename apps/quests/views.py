"""Quests pages (GM1): the quests with the first steps and the rhythm, the cause passport, the causes a member follows and the level-up moment. Signed in only; each page answers 404 while the feature is off for this member."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import redirect, render
from django.utils import timezone
from django.utils.translation import gettext
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_safe

from apps.core import markets
from apps.sponsors import sponsored

from . import days, forms, goals, goalsconfig, levelup, minors, services, share


def _gate(request):
    if not minors.may_use(request.user):
        raise Http404


@require_safe
@login_required
@never_cache
def index(request):
    _gate(request)
    journey = services.build(request.user, markets.of(request), timezone.localdate())
    return render(
        request, "quests/index.html", {"journey": journey, "goals_on": goalsconfig.enabled()}
    )


@require_safe
@login_required
@never_cache
def passport(request):
    _gate(request)
    return render(request, "quests/passport.html", {"passport": services.passport_of(request.user)})


@require_http_methods(["GET", "HEAD", "POST"])
@login_required
@never_cache
def causes(request):
    _gate(request)
    if request.method == "POST":
        form = forms.CausesForm(request.POST)
        if form.is_valid():
            services.save_causes(request.user, form.cleaned_data["causes"])
            messages.success(request, gettext("Your causes are saved."))
            return redirect("quests:index")
    else:
        form = forms.CausesForm(initial={"causes": services.followed(request.user)})
    return render(request, "quests/causes.html", {"form": form})


@require_safe
@login_required
@never_cache
def level_up(request):
    _gate(request)
    held = levelup.current(days.rows(request.user), timezone.localdate())
    if held is None:
        return redirect("pages:levels")  # no fruit level yet: the public ladder shows the way
    card = share.card(request, held.level) if minors.may_share(request.user) else None
    return render(request, "quests/level_up.html", {"level_up": held, "share": card})


@require_safe
@login_required
@never_cache
def community_goals(request):
    """GM2: the monthly thermometer of each launch metro of the member's market. A 404 while the switch is off."""
    _gate(request)
    if not goalsconfig.enabled():
        raise Http404
    today = timezone.localdate()
    sponsors = (
        sponsored.live(sponsored.GOAL, today)
        if sponsored.may_show(request.user, sponsored.GOAL)
        else {}
    )
    built = goals.build(markets.of(request), today, set(sponsors))
    return render(
        request, "quests/goals.html", {"thermometers": built, "month": today.replace(day=1)}
    )
