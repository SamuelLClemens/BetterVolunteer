"""The organization's volunteer day pages: the list, post a day, edit it with its sign-ups, and cancel it."""

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views.decorators.http import require_http_methods, require_POST, require_safe

from apps.orgs.access import manage
from apps.orgs.services import RuleError

from . import recurrence, roles, services, starters
from .models import Event
from .postform import OpportunityForm, RoleForm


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


def _post(mine, form, role_form, starter):
    """Make the day or every day of its series, with the first role on each, all or none."""
    causes = form.cleaned_data["causes"]
    found = (
        recurrence.create_series(mine, form.day_data(), causes, form.times)
        if form.times
        else [services.create(mine, form.day_data(), causes)]
    )
    if role_form is not None:
        fields = role_form.role_data()
        required, nice = (
            role_form.cleaned_data["skills_required"],
            role_form.cleaned_data["skills_nice"],
        )
        for number, event in enumerate(found):  # a series alerts members once, for its first day
            roles.add_role(mine, event, fields, required, nice, alert=number == 0)
        for other in starters.extra_roles(starter):
            extra = {
                "name": _(other["name"]),
                "spots": other["spots"],
                "min_age": other.get("min_age"),
            }
            for event in found:
                roles.add_role(mine, event, extra, other["required"], other["nice"], alert=False)
    return found


@require_http_methods(["GET", "POST"])
@manage
def new(request, org, mine):
    """Post an opportunity: a day, a repeating day or an ongoing role, with its first role."""
    _nonprofit(org)
    if not services.may_run_days(mine.role):
        raise PermissionDenied
    posting = request.method == "POST"
    starter = (request.POST.get("starter") or request.GET.get("starter") or "")[:40]
    day_initial, role_initial = ({}, {}) if posting else starters.initial(starter)
    form = OpportunityForm(request.POST or None, org=org, initial=day_initial)
    role_form = RoleForm(request.POST or None, initial=role_initial)
    role_form.use_required_attribute = (
        False  # the role is optional: an empty name posts a day without roles
    )
    wants_role = posting and bool(request.POST.get("role-name", "").strip())
    if posting and form.is_valid() and (not wants_role or role_form.is_valid()):
        try:
            with transaction.atomic():
                found = _post(mine, form, role_form if wants_role else None, starter)
        except RuleError as error:
            form.add_error(None, str(error))
        else:
            if len(found) > 1:
                messages.success(
                    request,
                    _(
                        "Volunteer days posted: %(count)d. Each stands alone: change or cancel any of them."
                    )
                    % {"count": len(found)},
                )
                return redirect("events:manage", org=org.slug)
            messages.success(request, _("Your volunteer day is posted."))
            return redirect("events:edit", org=org.slug, pk=found[0].pk)
    context = {"org": org, "form": form, "role_form": role_form, "event": None}
    context |= {"starter": starter, "starters": starters.choices()}
    return render(request, "events/form.html", context)


@require_http_methods(["GET", "POST"])
@manage
def edit(request, org, mine, pk):
    """Change a day and see who signed up; staff see the page but cannot change it."""
    _nonprofit(org)
    event = get_object_or_404(Event.objects.prefetch_related("causes"), pk=pk, org=org)
    can_run = services.may_run_days(mine.role) and not event.has_ended
    form = OpportunityForm(request.POST or None, instance=event, org=org) if can_run else None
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
    context["role_rows"] = roles.with_counts(event, entries=True)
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
