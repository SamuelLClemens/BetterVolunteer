"""The team's pages for roles (OP1): add, change and remove a role, answer a request, copy a day, and paste an announcement to draft one."""

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.http import require_http_methods, require_POST

from apps.orgs.access import manage
from apps.orgs.services import RuleError

from . import paste, roles, services, starters
from .models import Event, Role, RoleEntry
from .organizer import _nonprofit
from .postform import OpportunityForm, RoleForm


def _runner(org, mine):
    _nonprofit(org)
    if not services.may_run_days(mine.role):
        raise PermissionDenied


def _event(org, pk):
    return get_object_or_404(Event, pk=pk, org=org)


def _back(org, event):
    return redirect("events:edit", org=org.slug, pk=event.pk)


@require_http_methods(["GET", "POST"])
@manage
def role(request, org, mine, pk, rid=None):
    """Add a role to a day, or change one."""
    _runner(org, mine)
    event = _event(org, pk)
    instance = get_object_or_404(Role, pk=rid, event=event) if rid else None
    form = RoleForm(request.POST or None, instance=instance)
    if request.method == "POST" and form.is_valid():
        required, nice = form.cleaned_data["skills_required"], form.cleaned_data["skills_nice"]
        try:
            if instance:
                roles.update_role(mine, instance, form.role_data(), required, nice)
            else:
                roles.add_role(mine, event, form.role_data(), required, nice)
        except RuleError as error:
            form.add_error(None, str(error))
        else:
            messages.success(request, _("The role was saved."))
            return _back(org, event)
    return render(
        request,
        "events/role.html",
        {"org": org, "event": event, "role_form": form, "role": instance},
    )


@require_POST
@manage
def role_delete(request, org, mine, pk, rid):
    _runner(org, mine)
    event = _event(org, pk)
    try:
        roles.delete_role(mine, get_object_or_404(Role, pk=rid, event=event))
    except RuleError as error:
        messages.error(request, str(error))
    else:
        messages.success(request, _("The role was removed."))
    return _back(org, event)


@require_POST
@manage
def decide(request, org, mine, pk, eid, answer):
    """Confirm or decline a person who asked for a role that needs approval."""
    _runner(org, mine)
    event = _event(org, pk)
    entry = get_object_or_404(RoleEntry.objects.select_related("role"), pk=eid, role__event=event)
    try:
        roles.decide(mine, entry, answer == "approve")
    except RuleError as error:
        messages.error(request, str(error))
    else:
        messages.success(request, _("The person was told."))
    return _back(org, event)


@require_POST
@manage
def duplicate(request, org, mine, pk):
    """Copy a day with its roles to a week later; the copy opens for editing."""
    _runner(org, mine)
    try:
        with transaction.atomic():
            copy = roles.duplicate(mine, _event(org, pk))
    except RuleError as error:
        messages.error(request, str(error))
        return redirect("events:manage", org=org.slug)
    messages.success(
        request, _("The day was copied a week later. Check the date and change anything.")
    )
    return _back(org, copy)


@require_http_methods(["GET", "POST"])
@manage
def paste_draft(request, org, mine):
    """Paste an announcement; the posting form opens filled with what was found, nothing is saved yet."""
    _runner(org, mine)
    text = request.POST.get("text", "") if request.method == "POST" else ""
    if not text.strip():
        return render(request, "events/paste.html", {"org": org, "empty": request.method == "POST"})
    day, role_fields, found = paste.read(text)
    form = OpportunityForm(org=org, initial=day)
    role_form = RoleForm(initial={"name": _("Volunteer"), **role_fields})
    role_form.use_required_attribute = False  # the role is optional here too
    context = {"org": org, "form": form, "role_form": role_form, "event": None, "found": found}
    context |= {"starters": starters.choices(), "starter": ""}
    return render(request, "events/form.html", context)
