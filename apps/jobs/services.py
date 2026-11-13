"""Rules of job openings: only an approved nonprofit's team posts, edits and closes; a limit of open postings; who sees what; reports."""

from datetime import timedelta

from django.db import IntegrityError, transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from apps.nearme import places
from apps.orgs.services import RuleError

from . import config
from .models import JobOpening, JobReport

RUNNERS = ("owner", "admin", "coordinator")  # the same people who run volunteer days


def runs_jobs(org):
    """Only approved nonprofits post openings."""
    return org.kind == "nonprofit" and org.is_approved


def may_post(role):
    return role in RUNNERS


def visible():
    """Openings anyone may see: open, not expired, of an approved nonprofit."""
    return JobOpening.objects.filter(
        status="open", expires_on__gte=timezone.localdate(), org__status="approved"
    ).select_related("org")


def public_for_org(org):
    """Open openings to show on the nonprofit's own page."""
    if not config.enabled() or not org.is_approved:
        return []
    return list(visible().filter(org=org).order_by("-posted_on", "-id"))


def active_count(org):
    return JobOpening.objects.filter(
        org=org, status="open", expires_on__gte=timezone.localdate()
    ).count()


def _guard(org, role):
    if not runs_jobs(org):
        raise RuleError(_("Only approved nonprofits can post job openings."))
    if not may_post(role):
        raise RuleError(_("Only owners, admins and coordinators can change job openings."))


def _locate(job):
    found = places.locate(job.country, job.city) if job.city else None
    job.latitude, job.longitude = (found.latitude, found.longitude) if found else (None, None)


def _check_dates(expires_on):
    today = timezone.localdate()
    if expires_on < today:
        raise RuleError(_("The end date cannot be in the past."))
    if expires_on > today + timedelta(days=config.settings().max_days):
        raise RuleError(
            _("An opening can run for at most %(n)d days.") % {"n": config.settings().max_days}
        )


def post(org, role, user, data):
    """Create an opening. `data` holds the cleaned fields of the form."""
    _guard(org, role)
    _check_dates(data["expires_on"])
    with transaction.atomic():
        if active_count(org) >= config.settings().max_active_per_org:
            raise RuleError(
                _("You already have %(n)d open job openings. Close one first.")
                % {"n": config.settings().max_active_per_org}
            )
        job = JobOpening(org=org, country=org.country, created_by=user, **data)
        _locate(job)
        job.save()
    return job


def update(job, role, data):
    """Change an opening of the team's own nonprofit. A hidden or closed one cannot be changed."""
    _guard(job.org, role)
    if job.status != "open":
        raise RuleError(_("Only an open job opening can be changed."))
    _check_dates(data["expires_on"])
    for name, value in data.items():
        setattr(job, name, value)
    _locate(job)
    job.save()
    return job


def close(job, role):
    """Take an opening down. A hidden one stays hidden: only our team shows it again."""
    _guard(job.org, role)
    if job.status == "open":
        job.status = "closed"
        job.save(update_fields=["status"])


def report(user, job, reason):
    """A member reports an opening. Own team's openings and repeats are refused; the daily limit counts every send."""
    if reason not in dict(config.settings().reasons):
        raise RuleError(_("Choose a reason."))
    since = timezone.now() - timedelta(days=1)
    if JobReport.objects.filter(reporter=user, created_at__gte=since).count() >= (
        config.settings().reports_per_day
    ):
        raise RuleError(_("You have sent many reports today. Please try again tomorrow."))
    if job.org.memberships.filter(user=user).exists():
        raise RuleError(_("You cannot report your own nonprofit's opening."))
    try:
        with transaction.atomic():
            JobReport.objects.create(job=job, reporter=user, reason=reason)
    except IntegrityError:
        pass  # a repeat looks like a first report


def reason_label(code):
    return dict(config.settings().reasons).get(code, "")
