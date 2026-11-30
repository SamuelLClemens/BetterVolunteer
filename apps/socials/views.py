"""The member's actions on a social (slice SO3), all POST: say going or not for me, and ask the crew from the recap. Each answers 404 while the switch is off or when the social is not for this member, so nobody learns another day's social exists."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.urls import reverse
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from apps.belonging.http import back
from apps.orgs.services import RuleError

from . import access, invites, member, replies


@require_POST
@login_required
@never_cache
def reply(request, pk):
    """Going, or not for me (the social then never shows to this member again)."""
    if not access.may_see(request.user):
        raise Http404
    social = member.visible(request.user, pk)
    if social is None:
        raise Http404
    choice = request.POST.get("answer", "")
    try:
        replies.answer(request.user, pk, choice)
    except RuleError as problem:
        messages.error(request, str(problem))
    else:
        messages.success(
            request,
            _("You are going. See you there.")
            if choice == "going"
            else _("Done. This social will not show to you again."),
        )
    return back(request, reverse("events:detail", kwargs={"pk": social.event_id}))


@require_POST
@login_required
@never_cache
def ask_crew(request, pk, crew):
    """Ask a crew that signed up for the day: an in-app notice to its other adults who were there."""
    if not access.may_see(request.user):
        raise Http404
    social = member.visible(request.user, pk)
    if social is None:
        raise Http404
    try:
        invites.invite(request.user, pk, crew)
    except RuleError as problem:
        messages.error(request, str(problem))
    else:
        messages.success(request, _("Your crew is asked. They see it on the day's page."))
    return back(request, reverse("belonging:recap", kwargs={"event": social.event_id}))
