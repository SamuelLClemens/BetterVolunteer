"""Volunteer day rules: who may post, edit or cancel a day, who may join or leave, and what each page may list."""

import calendar
from datetime import UTC, date, datetime, time, timedelta

from django.db import transaction
from django.db.models import Count
from django.utils import timezone
from django.utils.translation import gettext as _

from apps.accounts import services as accounts
from apps.core import markets
from apps.orgs import services as orgs
from apps.orgs.services import RuleError
from apps.waivers import rules as waivers

from .models import Event, EventCause, SignUp

RUNNERS = (
    "owner",
    "admin",
    "coordinator",
)  # staff see their organization's days but do not change them
MAX_UPCOMING_PER_ORG = 100  # a brake on spam: open days one organization may have at once
MAX_UPCOMING_SIGNUPS = 30  # and on a person's open sign-ups


# --- Who may see what ---------------------------------------------------------------------------


def runs_days(org):
    """Only nonprofits post volunteer days; businesses sponsor them later (D5)."""
    return org.kind == "nonprofit"


def may_run_days(role):
    return role in RUNNERS


def listed():
    """Days anyone may see: published or cancelled, from approved organizations."""
    from apps.crews import holds  # imported late: crews builds on this module

    return holds.annotate_held(
        Event.objects.filter(org__status="approved")
        .exclude(proposal__hidden=True)  # EV1: a reported proposed day stays off every list
        .select_related("org")
        .prefetch_related("causes")
        .annotate(taken=Count("signups"))
        .order_by("starts_at", "id")  # a Count() query ignores Meta.ordering
    )


def upcoming(days=None):
    """Days that have not ended, soonest first."""
    return (listed() if days is None else days).filter(ends_at__gt=timezone.now())


def upcoming_count(country):
    """Open days that have not ended, from approved organizations, in one country: the launch gate of Explore and Calendar (apps/core/launch.py)."""
    return Event.objects.filter(
        org__status="approved", status="published", ends_at__gt=timezone.now(), country=country
    ).count()


def find(user, pk):
    """The day if this person may see it (everyone for a listed one; the team for its own), else None."""
    from apps.crews import holds  # imported late: crews builds on this module
    from apps.proposals import services as proposals  # imported late, like holds

    event = holds.annotate_held(
        Event.objects.filter(pk=pk)
        .select_related("org")
        .prefetch_related("causes")
        .annotate(taken=Count("signups"))
    ).first()
    if event is None or (not event.org.is_approved and orgs.role_of(user, event.org) is None):
        return None
    return (
        event if proposals.visible(user, event) else None
    )  # EV1: a reported day shows to its team only


def for_org(org, soon=False):
    """An organization's own days, with sign-up counts; `soon`: in progress or starting within a day."""
    days = org.events.prefetch_related("causes").annotate(taken=Count("signups"))
    days = days.order_by("starts_at", "id")
    if soon:
        now = timezone.now()
        days = days.filter(ends_at__gt=now, starts_at__lt=now + timedelta(days=1))
        return days.exclude(status="cancelled")
    return days


def public_for_org(org):
    """Open upcoming days to show on the organization's public page."""
    return upcoming(listed().filter(org=org)).filter(status="published")


def signed_up(user, event):
    return user.is_authenticated and SignUp.objects.filter(user=user, event=event).exists()


def _joined(user):
    return SignUp.objects.filter(user=user).values("event_id")


def mine(user):
    """The days this person joined that have not ended, soonest first."""
    return upcoming(listed().filter(pk__in=_joined(user)))


def next_for(user):
    """The next open day this person joined, for member home."""
    return mine(user).filter(status="published").first()


# --- Posting and changing days ------------------------------------------------------------------


def _check_runner(actor, event=None):
    """The person's membership must belong to the day's organization and have a role that runs days."""
    if not runs_days(actor.org) or not may_run_days(actor.role):
        raise RuleError(_("Your role cannot change volunteer days."))
    if event is not None and event.org_id != actor.org_id:
        raise RuleError(_("This volunteer day belongs to another organization."))


def _set_causes(event, causes):
    event.causes.exclude(cause__in=causes).delete()
    for cause in causes:
        EventCause.objects.get_or_create(event=event, cause=cause)


@transaction.atomic
def create(actor, data, causes):
    """Post a volunteer day for the actor's (approved) organization."""
    _check_runner(actor)
    if not actor.org.is_approved:
        raise RuleError(_("You can post volunteer days once your organization is approved."))
    open_days = actor.org.events.filter(ends_at__gt=timezone.now()).count()
    if open_days >= MAX_UPCOMING_PER_ORG:
        raise RuleError(
            _("You already have %(count)d upcoming days. Cancel one or wait for it to pass.")
            % {"count": MAX_UPCOMING_PER_ORG}
        )
    event = Event.objects.create(org=actor.org, created_by=actor.user, **data)
    _set_causes(event, causes)
    return event


@transaction.atomic
def update(actor, event, data, causes):
    """Change a day that has not ended; places cannot drop below the people already signed up."""
    _check_runner(actor, event)
    if event.has_ended:
        raise RuleError(_("A volunteer day that has ended cannot be changed."))
    capacity = data.get("capacity")
    if capacity is not None and capacity < event.signups.count():
        raise RuleError(_("Places cannot be fewer than the people already signed up."))
    for name, value in data.items():
        setattr(event, name, value)
    event.save()
    _set_causes(event, causes)
    from apps.volunteers import waiting  # imported late: it builds on this module

    waiting.fill(event)  # NP2: more places, so the waiting list moves up
    return event


def cancel(actor, event):
    """Cancel a day; the page stays up so people who joined can see why their plan changed."""
    _check_runner(actor, event)
    if event.has_ended:
        raise RuleError(_("A volunteer day that has ended cannot be cancelled."))
    event.status = "cancelled"
    event.save(update_fields=["status", "updated_at"])


def roster(event):
    """Who signed up, in order (the organization's team sees names; other volunteers see only the count)."""
    return event.signups.select_related("user")


# --- Joining and leaving -------------------------------------------------------------------------


@transaction.atomic
def join(user, event):
    """Sign this person up. Joining twice changes nothing; a full, cancelled or finished day refuses."""
    from apps.crews import holds  # imported late: crews builds on this module
    from apps.proposals import rules as proposals  # imported late, like holds

    event = Event.objects.select_for_update(of=("self",)).select_related("org").get(pk=event.pk)
    if not event.org.is_approved:
        raise RuleError(_("This volunteer day is not open."))
    holds.settle(
        event
    )  # SO1: places held past their time are free again, and the waiting list is offered them
    holds.convert_own(
        user, event
    )  # SO1: a place held for this person stops counting as it becomes their sign-up
    if SignUp.objects.filter(user=user, event=event).exists():
        return
    if event.is_cancelled or event.has_ended:
        raise RuleError(_("This volunteer day is no longer open."))
    if event.is_full:
        raise RuleError(_("This volunteer day is full."))
    if event.roles.exists():
        raise RuleError(_("Choose one of this day's roles."))
    waivers.check(user, event)  # C14: a day that requires a waiver is joined after accepting it
    proposals.check_join(user, event)  # EV1: a proposed day asks for 18+ and a risk tick
    open_signups = SignUp.objects.filter(user=user, event__ends_at__gt=timezone.now()).count()
    if open_signups >= MAX_UPCOMING_SIGNUPS:
        raise RuleError(
            _("You have joined %(count)d upcoming days already. Leave one before joining another.")
            % {"count": MAX_UPCOMING_SIGNUPS}
        )
    SignUp.objects.create(user=user, event=event)


@transaction.atomic
def leave(user, event):
    """Take this person off a day that has not started (an ongoing role, any time before it stops); a past sign-up is the record of the day. A freed role spot goes to the role's waiting list, a freed place on a day without roles to the day's (NP2)."""
    from apps.volunteers import waiting  # imported late, like roles: both build on this module

    from . import roles

    if event.starts_at <= timezone.now() and not event.ongoing:
        raise RuleError(_("You can only leave a day that has not started."))
    role_id = (
        SignUp.objects.filter(user=user, event=event).values_list("role_id", flat=True).first()
    )
    SignUp.objects.filter(user=user, event=event).delete()
    roles.after_leave(event, user, role_id)
    waiting.fill(event)


# --- The calendar --------------------------------------------------------------------------------


def days_between(user, start, end, only_mine=False, with_causes=True, country=None):
    """{local date: [days]} for the dates start to end (both included), each day on its venue's clock.
    `with_causes=False` skips loading each day's causes. `country` keeps one market's days (L5a, a blank one is the site's own); a member's own days are never narrowed."""
    low = datetime.combine(start, time.min, tzinfo=UTC) - timedelta(days=1)  # a venue's clock runs
    high = datetime.combine(end, time.min, tzinfo=UTC) + timedelta(days=2)  # up to a day off UTC
    days = listed().filter(starts_at__gte=low, starts_at__lt=high)
    if not with_causes:
        days = days.prefetch_related(None)
    if only_mine and user.is_authenticated:
        days = days.filter(pk__in=_joined(user))
    else:
        days = days.filter(country=country or markets.default_market())  # never both (M1)
    grouped = {}
    for event in days:
        local = event.local_start.date()
        if start <= local <= end:
            grouped.setdefault(local, []).append(event)
    return grouped


def month_days(user, year, month, only_mine=False, country=None):
    """(local date, [days]) for each date in the month that has a day, by the venue's clock."""
    last = calendar.monthrange(year, month)[1]
    found = days_between(
        user, date(year, month, 1), date(year, month, last), only_mine, country=country
    )
    return sorted(found.items())


def org_to_post_for(user):
    """The first approved nonprofit this person may post volunteer days for, or None (for the calendar's next step)."""
    if not user.is_authenticated:
        return None
    for membership in orgs.memberships_of(user):
        if (
            may_run_days(membership.role)
            and runs_days(membership.org)
            and membership.org.is_approved
        ):
            return membership.org
    return None


# --- Accounts ------------------------------------------------------------------------------------


@accounts.exporter("volunteer_days")
def export(user):
    """Part of "Download my data": the days this person joined."""
    return [
        {
            "title": signup.event.title,
            "organization": signup.event.org.name,
            "starts_at": signup.event.starts_at.isoformat(),
            "joined": signup.created_at.isoformat(),
        }
        for signup in user.signups.select_related("event__org")
    ]
