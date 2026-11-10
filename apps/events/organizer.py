"""The organization's volunteer day pages: the list, post a day, edit it with its sign-ups, and cancel it."""

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views.decorators.http import require_http_methods, require_POST, require_safe

from apps.orgs.access import manage
from apps.orgs.services import RuleError

from . import recurrence, services
from .forms import DayForm
from .models import Event


def _nonprofit(org):
    """Volunteer days belong to nonprofits; a business has no such pages."""
    if not services.runs_days(org):
        raise Http404


@require_safe
@manage
def days(request, org, mine):
    """Upcoming and past days with their sign-ups; the primary action is to post a new day."""
    _nonprofit(org)
    now = timezone.now()
    context = {
        "org": org,
        "can_run": services.may_run_days(mine.role),
        "upcoming": services.for_org(org).filter(ends_at__gt=now),
        "past": services.for_org(org).filter(ends_at__lte=now).order_by("-starts_at")[:20],
    }
    return render(request, "events/manage.html", context)


@require_http_methods(["GET", "POST"])
@manage
def new(request, org, mine):
    """Post a volunteer day."""
    _nonprofit(org)
    if not services.may_run_days(mine.role):
        raise PermissionDenied
    form = DayForm(request.POST or None, org=org)
    if request.method == "POST" and form.is_valid():
        try:
            if (
                form.times
            ):  # a weekly or monthly day: every repeat is made now and stands alone (L8a)
                found = recurrence.create_series(
                    mine, form.day_data(), form.cleaned_data["causes"], form.times
                )
                event = found[0]
            else:
                event = services.create(mine, form.day_data(), form.cleaned_data["causes"])
        except RuleError as error:
            form.add_error(None, str(error))
        else:
            if form.times:
                messages.success(
                    request,
                    _(
                        "Volunteer days posted: %(count)d. Each stands alone: change or cancel any of them."
                    )
                    % {"count": len(found)},
                )
                return redirect("events:manage", org=org.slug)
            messages.success(request, _("Your volunteer day is posted."))
            return redirect("events:edit", org=org.slug, pk=event.pk)
    return render(request, "events/form.html", {"org": org, "form": form, "event": None})


@require_http_methods(["GET", "POST"])
@manage
def edit(request, org, mine, pk):
    """Change a day and see who signed up; staff see the page but cannot change it."""
    _nonprofit(org)
    event = get_object_or_404(Event.objects.prefetch_related("causes"), pk=pk, org=org)
    can_run = services.may_run_days(mine.role) and not event.has_ended
    form = DayForm(request.POST or None, instance=event, org=org) if can_run else None
    if request.method == "POST":
        if not can_run:
            raise PermissionDenied
        if form.is_valid():
            try:
                services.update(mine, event, form.day_data(), form.cleaned_data["causes"])
            except RuleError as error:
                form.add_error(None, str(error))
            else:
                messages.success(request, _("Your volunteer day was saved."))
                return redirect("events:edit", org=org.slug, pk=event.pk)
    context = {"org": org, "form": form, "event": event, "can_run": can_run}
    context["people"] = services.roster(event)
    context["sent"] = event.messages.all()[:10] if event else []
    context["listed"] = org.is_approved
    return render(request, "events/form.html", context)


@require_POST
@manage
def cancel(request, org, mine, pk):
    _nonprofit(org)
    if not services.may_run_days(mine.role):
        raise PermissionDenied
    event = get_object_or_404(Event, pk=pk, org=org)
    try:
        services.cancel(mine, event)
    except RuleError as error:
        messages.error(request, str(error))
    else:
        messages.success(
            request,
            _("The volunteer day is cancelled. People who joined will see that on its page."),
        )
    return redirect("events:edit", org=org.slug, pk=event.pk)
