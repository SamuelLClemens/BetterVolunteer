"""The team's page action for writing to a day's volunteers (L8b): one POST from the day's own page."""

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect
from django.utils.translation import ngettext
from django.views.decorators.http import require_POST

from apps.orgs.access import manage
from apps.orgs.services import RuleError

from . import messaging, services
from .models import Event


@require_POST
@manage
def write(request, org, mine, pk):
    if not services.runs_days(org):
        raise PermissionDenied
    event = get_object_or_404(Event, pk=pk, org=org)
    try:
        count = messaging.send(mine, event, request.POST.get("message", ""))
    except RuleError as error:
        messages.error(request, str(error))
    else:
        messages.success(
            request,
            ngettext(
                "Your message went to %(count)s person. It is in their notices and, if they allow it, their email.",
                "Your message went to %(count)s people. It is in their notices and, if they allow it, their email.",
                count,
            )
            % {"count": count},
        )
    return redirect("events:edit", org=org.slug, pk=event.pk)
