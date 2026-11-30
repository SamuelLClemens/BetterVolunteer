"""A nonprofit team's waiver page (slice C14): the versions, a form that adds the next one (owners and admins), and one switch for each upcoming day that requires the current version. Other teams and visitors get 404; a coordinator or staff member only reads."""

from django.contrib import messages
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from apps.events.models import Event
from apps.orgs.access import manage
from apps.orgs.services import RuleError

from . import config, rules
from .models import DayWaiver, Waiver


def _ready(org):
    if not config.enabled() or org.kind != "nonprofit":
        raise Http404


@manage
def page(request, org, mine):
    _ready(org)
    typed = {}
    if request.method == "POST":
        typed = {"title": request.POST.get("title", ""), "body": request.POST.get("body", "")}
        try:
            made = rules.publish(mine.role, org, request.user, typed["title"], typed["body"])
        except RuleError as problem:
            messages.error(request, str(problem))
        else:
            messages.success(
                request,
                _("Version %(number)d is now the current waiver.") % {"number": made.number},
            )
            return redirect("waivers:manage", org=org.slug)
    required = set(DayWaiver.objects.filter(event__org=org).values_list("event_id", flat=True))
    days = list(
        Event.objects.filter(org=org, ends_at__gt=timezone.now())
        .exclude(status="cancelled")
        .order_by("starts_at")
    )
    context = {
        "org": org,
        "versions": Waiver.objects.filter(org=org),
        "days": [(day, day.pk in required) for day in days],
        "can_edit": rules.EDITORS.count(mine.role) > 0,
        "typed": typed,
        "max_body": config.body_max(),
    }
    return render(request, "waivers/manage.html", context)


@manage
@require_POST
def day(request, org, mine, event):
    _ready(org)
    chosen = get_object_or_404(Event, pk=event, org=org)
    try:
        rules.set_required(mine.role, request.user, chosen, request.POST.get("required") == "1")
    except RuleError as problem:
        messages.error(request, str(problem))
    return redirect("waivers:manage", org=org.slug)
