"""Member home: a signed-in person's start page, laid out like the owner's Member mock-up."""

from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe

from apps.core import markets
from apps.hours.forms import LogForm
from apps.profiles import look
from apps.quests import services as quests

from . import firstday, services


@require_safe
@login_required
@never_cache
def index(request):
    home = services.build(request.user, country=markets.of(request))
    log_form = LogForm(initial={"worked_on": timezone.localdate()}, country=markets.of(request))
    del log_form.fields["description"]  # optional, and left out of the compact form on this page
    journey = quests.home_card(request.user, timezone.localdate())  # GM1: None while quests are off
    context = {
        "home": home,
        "standing": home.standing,
        "log_form": log_form,
        "journey": journey,
        "built": look.built_for(request.user),
    }
    return render(request, "home/index.html", context)


@require_safe
@login_required
@never_cache
def first_day(request):
    """The first page after joining as a member: pick a day near you, or the promise to be told when one opens."""
    days = firstday.days_for(request.user, markets.of(request))
    return render(request, "home/first_day.html", {"days": days, "city": request.user.city})
