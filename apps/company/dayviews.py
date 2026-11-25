"""The nonprofit's page for team days (slice BZ2; legal item 177): the requests businesses made for its volunteer days, which its owners, admins and coordinators accept or decline, and the accepted days still to come. The rest of the team reads."""

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.shortcuts import redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.http import require_http_methods

from apps.orgs import services as orgs
from apps.orgs.access import manage

from . import config, teamdays


@require_http_methods(["GET", "POST"])
@manage
def inbox(request, org, mine):
    if org.kind != "nonprofit" or not config.settings().team_days_enabled:
        raise Http404
    can_decide = teamdays.may_decide(mine.role)
    if request.method == "POST":
        if not can_decide:
            raise PermissionDenied
        choice = request.POST.get("action")
        try:
            pk = int(request.POST.get("pk", ""))
        except ValueError:
            pk = 0
        try:
            row = teamdays.decide(request.user, org, pk, choice == "accept")
        except orgs.RuleError as problem:
            messages.error(request, str(problem))
        else:
            if row.state == "accepted":
                messages.success(
                    request, _("Accepted. Their colleagues sign up on the day's page like anyone.")
                )
            else:
                messages.success(request, _("Declined."))
        return redirect("company:team_days", org=org.slug)
    waiting, accepted = teamdays.inbox(org)
    context = {"org": org, "waiting": waiting, "accepted": accepted, "can_decide": can_decide}
    return render(request, "company/team_days.html", context)
