"""The nonprofit team's inbox (slice N1): new sign-ups and role requests with how long each has waited, and the team's own median. Team members only; another organisation's rows look as if they do not exist."""

from django.contrib import messages
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST, require_safe

from apps.orgs.access import manage
from apps.orgs.services import RuleError

from . import config, services
from .models import Intake


def _nonprofit(org):
    if org.kind != "nonprofit" or not config.settings().inbox_enabled:
        raise Http404


@require_safe
@manage
def inbox(request, org, mine):
    _nonprofit(org)
    now = timezone.now()
    rows = services.inbox(org, now)
    for row in rows:
        row.waited = services.words((now - row.created_at).total_seconds())
        row.is_old = (now - row.created_at).days >= config.settings().nudge_after_days
    found = services.measure(org, now)
    enough = found.count >= config.settings().team_min_responses
    return render(
        request,
        "responses/inbox.html",
        {
            "org": org,
            "rows": rows,
            "can_answer": services.may_answer(mine.role),
            "answers": found.count,
            "median": services.words(found.seconds) if enough else None,
            "min_answers": config.settings().team_min_responses,
            "days": config.settings().window_days,
            "nudge_days": config.settings().nudge_after_days,
            "badge_line": services.badge_line(org, now),
        },
    )


@require_POST
@manage
def seen(request, org, mine, pk):
    _nonprofit(org)
    intake = get_object_or_404(Intake, pk=pk, org=org)
    try:
        services.seen(mine, intake)
    except RuleError as error:
        messages.error(request, str(error))
    else:
        messages.success(request, _("Marked as seen."))
    return redirect("responses:inbox", org=org.slug)
