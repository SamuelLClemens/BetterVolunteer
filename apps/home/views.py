"""Member home: a signed-in person's start page, laid out like the owner's Member mock-up."""

from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe

from apps.core import markets
from apps.hours.forms import LogForm

from . import services


@require_safe
@login_required
@never_cache
def index(request):
    home = services.build(request.user, country=markets.of(request))
    log_form = LogForm(initial={"worked_on": timezone.localdate()})
    del log_form.fields["description"]  # optional, and left out of the compact form on this page
    context = {"home": home, "standing": home.standing, "log_form": log_form}
    return render(request, "home/index.html", context)
