"""The recap pages (SO2): the member's own recap of a day, sharing it with connections, and one-tap kudos. Every page answers 404 while its switch is off, for a minor, and to anyone whose recap it is not, so nobody learns that another person's recap exists."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from apps.audience.models import CONNECTIONS, ONLY_ME
from apps.events.models import Event
from apps.orgs.services import RuleError

from . import access, kudos, recappage, recaps
from .http import noindex


def _own_or_404(request, event):
    if not access.may_recap(request.user):
        raise Http404
    recap = recaps.find_for(request.user, event)
    if recap is None:
        raise Http404
    return recap


@login_required
@never_cache
def show(request, event):
    """One recap: only the member whose it is can open it."""
    recap = _own_or_404(request, event)
    return noindex(render(request, "belonging/recap.html", recappage.context(request, recap)))


@require_POST
@login_required
@never_cache
def share(request, event):
    """Choose who sees this recap in the calm lists: only the member (the default) or their connections."""
    recap = _own_or_404(request, event)
    chosen = request.POST.get("audience", "")
    if chosen not in (ONLY_ME, CONNECTIONS):
        messages.error(request, _("Choose who sees this recap."))
        return redirect("belonging:recap", event=event)
    recap.shared_with = chosen
    recap.save(update_fields=["shared_with"])
    if chosen == CONNECTIONS:
        messages.success(request, _("Your connections can now see this recap."))
    else:
        messages.success(request, _("Only you can see this recap."))
    return redirect("belonging:recap", event=event)


@require_POST
@login_required
@never_cache
def send_kudos(request, event, code):
    """One tap of kudos to a person met on the day."""
    if not access.may_kudos(request.user):
        raise Http404
    day = get_object_or_404(Event, pk=event)
    try:
        kudos.give(request.user, day, code, request.POST.get("kind", ""))
    except RuleError as problem:
        messages.error(request, str(problem))
    else:
        messages.success(request, _("Kudos sent. They see the kind of kudos, not who sent it."))
    return redirect("belonging:recap", event=event)
