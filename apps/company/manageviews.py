"""The business team's page for company volunteering (slice BZ2): its work domains, paid volunteer time, challenges, volunteer grant pledge and team days, each behind its own switch; owners and admins change, the rest of the team reads. Also the team's CSV. Both answer 404 for a nonprofit, a business not yet approved, or while every part is off."""

import codecs
import csv
from collections import namedtuple

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.http import Http404, HttpResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views.decorators.http import require_http_methods, require_safe

from apps.hours.report import plain
from apps.orgs import services as orgs
from apps.orgs.access import manage

from . import config, domains, goals, grants, report, teamdays
from .models import Challenge

Action = namedtuple(
    "Action", "flag run done"
)  # the switch it needs, what it does, the sentence after


def _post(request, name):
    return request.POST.get(name, "")


def _pk(request):
    """The row a button names, or 0 (which matches nothing) when it is not a whole number."""
    try:
        return int(request.POST.get("pk", ""))
    except ValueError:
        return 0


ACTIONS = {
    "domain_add": Action(
        "join_enabled",
        lambda r, org: domains.claim(r.user, org, _post(r, "domain")),
        lambda: _("The domain was added. Staff check it before colleagues can join by it."),
    ),
    "domain_remove": Action(
        "join_enabled",
        lambda r, org: domains.release(r.user, org, _pk(r)),
        lambda: _("The domain was removed."),
    ),
    "time_off": Action(
        "team_enabled",
        lambda r, org: goals.set_time_off(r.user, org, _post(r, "hours")),
        lambda: _("Your paid volunteer hours are saved."),
    ),
    "challenge_add": Action(
        "team_enabled",
        lambda r, org: goals.add_challenge(
            r.user,
            org,
            _post(r, "name"),
            _post(r, "goal"),
            _post(r, "starts_on"),
            _post(r, "ends_on"),
        ),
        lambda: _("The challenge was added."),
    ),
    "challenge_remove": Action(
        "team_enabled",
        lambda r, org: goals.remove_challenge(r.user, org, _pk(r)),
        lambda: _("The challenge was removed."),
    ),
    "grant_set": Action(
        "grants_enabled",
        lambda r, org: grants.pledge(r.user, org, _post(r, "amount")),
        lambda: _(
            "Your pledge is saved. You pay the nonprofits yourself: the site moves no money."
        ),
    ),
    "grant_end": Action(
        "grants_enabled",
        lambda r, org: grants.end(r.user, org),
        lambda: _("Your pledge has ended. Hours worked from tomorrow are not covered."),
    ),
    "day_propose": Action(
        "team_days_enabled",
        lambda r, org: teamdays.propose(r.user, org, _post(r, "event"), _post(r, "expected")),
        lambda: _("Your request was sent to the nonprofit."),
    ),
    "day_withdraw": Action(
        "team_days_enabled",
        lambda r, org: teamdays.withdraw(r.user, org, _pk(r)),
        lambda: _("The request was withdrawn."),
    ),
}


def _ready(org):
    if org.kind != "business" or not org.is_approved or not config.settings().any_on:
        raise Http404


def _context(org, current, can_edit):
    live = grants.current(org) if current.grants_enabled else None
    return {
        "org": org,
        "can_edit": can_edit,
        "current": current,
        "domains": list(org.work_domains.all()) if current.join_enabled else [],
        "hours": goals.time_off(org) if current.team_enabled else 0,
        "most_hours": current.vto_max_hours,
        "challenges": list(
            Challenge.objects.filter(business=org, ends_on__gte=timezone.localdate())
        )
        if current.team_enabled
        else [],
        "live": live,
        "rate": grants.rate_text(live) if live else "",
        "days": teamdays.for_business(org) if current.team_days_enabled else [],
        "choices": teamdays.choices(org) if current.team_days_enabled and can_edit else [],
        "today": timezone.localdate().isoformat(),
    }


@require_http_methods(["GET", "POST"])
@manage
def page(request, org, mine):
    _ready(org)
    current = config.settings()
    can_edit = orgs.may_edit(mine.role)
    if request.method == "POST":
        if not can_edit:
            raise PermissionDenied
        action = ACTIONS.get(request.POST.get("action", ""))
        if action is None or not getattr(current, action.flag):
            messages.error(request, _("Choose what to change first."))
        else:
            try:
                action.run(request, org)
            except orgs.RuleError as problem:
                messages.error(request, str(problem))
            else:
                messages.success(request, action.done())
        return redirect("company:manage", org=org.slug)
    return render(request, "company/manage.html", _context(org, current, can_edit))


@require_safe
@manage
def report_csv(request, org, mine):
    """The team's figures as a CSV for any team member: what the page shows, each under the floor of 10 people."""
    _ready(org)
    if not config.settings().team_enabled:
        raise Http404
    built = report.of(org)
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    name = f"company-{org.slug}-{timezone.localdate().isoformat()}.csv"
    response["Content-Disposition"] = f'attachment; filename="{name}"'
    response["Cache-Control"] = "no-store"
    response.write(codecs.BOM_UTF8.decode("utf-8"))
    writer = csv.writer(response)
    writer.writerow([_("Company volunteering"), plain(org.name)])
    writer.writerow([_("From"), built.since.isoformat()])
    writer.writerow([_("To"), built.until.isoformat()])
    writer.writerow([])
    writer.writerow([_("Figure"), _("Value")])
    for title, rows in built.groups:
        writer.writerow([plain(title)])
        for row in rows:
            writer.writerow([plain(row.label), plain(row.cell.text)])
    return response
