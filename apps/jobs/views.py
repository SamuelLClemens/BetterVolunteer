"""Pages of job openings: the public list and one opening, a member's report, and the team's pages. Every page is a 404 while the switch is off. Applying is a link to the nonprofit's own page: nothing about an applicant reaches or stays on this site."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views.decorators.cache import patch_cache_control
from django.views.decorators.http import require_http_methods, require_POST, require_safe

from apps.core import markets
from apps.events.schema import as_script
from apps.nearme import places
from apps.orgs import services as org_services
from apps.orgs.access import manage as team_only
from apps.orgs.services import RuleError

from . import config, schema, search, services
from .forms import FilterForm, JobForm, ReportForm
from .models import JobOpening

KM_PER_MILE = 1.609344
FIELDS = (
    "title",
    "summary",
    "kind",
    "cause",
    "city",
    "remote",
    "apply_url",
    "contact",
    "expires_on",
)


def _on():
    if not config.enabled():
        raise Http404


def _distance(km, unit):
    if unit == "mi":
        return _("%(n)d mi") % {"n": round(km / KM_PER_MILE)} if km >= 0.8 else _("under 1 mi")
    return _("%(n)d km") % {"n": round(km)} if km >= 0.5 else _("under 1 km")


@require_safe
def listing(request):
    """Open openings in the visitor's market, newest first or nearest first when a city or ZIP is typed."""
    _on()
    market = markets.of(request)
    form = FilterForm(request.GET, market)
    typed = form.value("place").strip()
    origin = places.locate(market, typed) if typed else None
    radius = int(form.value("radius")) * (KM_PER_MILE if form.unit == "mi" else 1)
    found = search.find(
        market,
        cause=form.value("cause"),
        kind=form.value("kind"),
        remote_only=bool(form.value("remote")),
        origin=origin,
        radius_km=radius,
    )
    for job in found.jobs:
        km = getattr(job, "km", None)
        job.away = _distance(km, form.unit) if km is not None else ""
    context = {
        "form": form,
        "market": market,
        "result": found,
        "typed": typed,
        "origin": origin,
        "not_found": bool(typed) and origin is None,
    }
    response = render(request, "jobs/list.html", context)
    patch_cache_control(response, private=True, no_store=True)
    return response


@require_safe
def detail(request, pk):
    """One opening. Anyone sees a live one; the nonprofit's own team also sees one that is closed, expired or hidden, with a notice."""
    _on()
    job = get_object_or_404(JobOpening.objects.select_related("org"), pk=pk)
    role = org_services.role_of(request.user, job.org)
    live = job.is_live and job.org.is_approved
    if not live and role is None:
        raise Http404
    posting = None
    if live and config.settings().structured_data:
        org_url = request.build_absolute_uri(job.org.get_absolute_url())
        posting = schema.job_posting(
            job, request.build_absolute_uri(job.get_absolute_url()), org_url
        )
    context = {
        "job": job,
        "live": live,
        "role": role,
        "posting": as_script(posting) if posting else None,
    }
    return render(request, "jobs/detail.html", context)


@require_http_methods(["GET", "POST"])
@login_required
def report(request, pk):
    """A signed-in member reports an opening; every outcome ends on the same page, so a report cannot be used to probe."""
    _on()
    job = get_object_or_404(JobOpening.objects.select_related("org"), pk=pk)
    if not (job.is_live and job.org.is_approved):
        raise Http404
    form = ReportForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            services.report(request.user, job, form.cleaned_data["reason"])
        except RuleError as error:
            form.add_error(None, str(error))
        else:
            messages.success(request, _("Thank you. Our team will look at this report."))
            return redirect("jobs:detail", pk=job.pk)
    return render(request, "jobs/report.html", {"job": job, "form": form})


@require_safe
@team_only
def manage(request, org, mine):
    """The team's openings, newest first, with who may post."""
    _on()
    if org.kind != "nonprofit":
        raise Http404
    context = {
        "org": org,
        "rows": org.jobs.order_by("-posted_on", "-id"),
        "can_post": services.runs_jobs(org) and services.may_post(mine.role),
        "active": services.active_count(org),
        "limit": config.settings().max_active_per_org,
        "today": timezone.localdate(),
    }
    return render(request, "jobs/manage.html", context)


@require_http_methods(["GET", "POST"])
@team_only
def edit(request, org, mine, pk=None):
    """Post a new opening or change an open one."""
    _on()
    if org.kind != "nonprofit":
        raise Http404
    job = get_object_or_404(JobOpening, pk=pk, org=org) if pk else None
    if not services.may_post(mine.role):
        raise PermissionDenied
    initial = {name: getattr(job, name) for name in FIELDS} if job else None
    form = JobForm(request.POST or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        try:
            if job:
                services.update(job, mine.role, form.cleaned_data)
            else:
                services.post(org, mine.role, request.user, form.cleaned_data)
        except RuleError as error:
            form.add_error(None, str(error))
        else:
            messages.success(request, _("Your job opening is saved."))
            return redirect("jobs:manage", org=org.slug)
    return render(request, "jobs/form.html", {"org": org, "form": form, "job": job})


@require_POST
@team_only
def close(request, org, mine, pk):
    """Take an opening down."""
    _on()
    job = get_object_or_404(JobOpening, pk=pk, org=org)
    try:
        services.close(job, mine.role)
    except RuleError:
        raise PermissionDenied from None
    messages.success(request, _("The job opening is closed."))
    return redirect("jobs:manage", org=org.slug)
