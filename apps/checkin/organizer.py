"""The organization's check-in code screen: a rotating QR code for the entrance of a day that is open for check-in."""

from django.http import Http404
from django.shortcuts import get_object_or_404, render
from django.utils import timezone
from django.views.decorators.http import require_safe

from apps.events import services as days
from apps.events.models import Event
from apps.orgs.access import manage

from . import rotating, services


@require_safe
@manage
def code(request, org, mine, pk):
    """The code for one day, new on every load (the page asks for a fresh one every `ROTATE_SECONDS`).

    Every team member may show it, so a door volunteer can; it only works for people who joined the day."""
    if not days.runs_days(org):
        raise Http404
    event = get_object_or_404(Event.objects.select_related("org"), pk=pk, org=org)
    now = timezone.now()
    live = (
        org.is_approved
        and not event.is_cancelled
        and event.starts_at - services.EARLY <= now <= event.ends_at + services.LATE
    )
    url = request.build_absolute_uri(f"/c/{rotating.make(event)}") if live else ""
    context = {
        "org": org,
        "event": event,
        "live": live,
        "url": url,
        "svg": rotating.svg(url) if live else "",
        "rotate": rotating.ROTATE_SECONDS,
        "opens_at": event.starts_at - services.EARLY,
        "closed": now > event.ends_at + services.LATE,
    }
    return render(request, "checkin/code.html", context)
