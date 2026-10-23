"""Member home: a signed-in person's start page with Now, Next, hours and level."""

from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.views.decorators.http import require_safe

from apps.events import services as days
from apps.hours import services as hours
from apps.levels import services as levels
from apps.orgs.services import invitations_for


@require_safe
@login_required
def index(request):
    context = {
        "invites": invitations_for(request.user),
        "next_day": days.next_for(request.user),
        "hours": hours.totals_for_user(request.user),
        "standing": levels.standing(request.user),
    }
    return render(request, "home/index.html", context)
