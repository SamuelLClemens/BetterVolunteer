"""The actions of event proposals (slice EV1): send, withdraw, accept (which posts an ordinary day through the events rules) or decline, tick the risk statement, and report a day (which hides it)."""

from datetime import timedelta

from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from django.utils.translation import gettext as _

from apps.events import services as event_services
from apps.orgs import services as orgs
from apps.orgs.services import RuleError

from . import config, rules, texts
from .models import EventReport, Proposal, RiskAcceptance

DAY_FIELDS = (
    "title",
    "description",
    "starts_at",
    "ends_at",
    "timezone",
    "venue_name",
    "address",
    "city",
    "latitude",
    "longitude",
    "radius_m",
    "capacity",
)


@transaction.atomic
def submit(user, host, data, typed_name, business=None):
    """Send a proposal to a claimed nonprofit. Sending is the host statement: the typed name is the signature."""
    rules.may_propose(user, business)
    if host.kind != "nonprofit" or not host.is_approved:
        raise RuleError(_("Only a claimed nonprofit can host a proposed day."))
    typed_name = (typed_name or "").strip()
    if not typed_name:
        raise RuleError(_("Type your full name to accept the host statement."))
    if data["place_country"] != host.country:
        raise RuleError(_("The place must be in the host's country."))
    if data["starts_at"] < timezone.now() + timedelta(days=config.min_notice_days()):
        raise RuleError(_("Propose a day that starts later, so the host has time to answer."))
    return Proposal.objects.create(
        proposer=user,
        business=business,
        host=host,
        host_text_version=texts.HOST_VERSION,
        host_typed_name=typed_name,
        host_accepted_at=timezone.now(),
        **data,
    )


@transaction.atomic
def withdraw(user, proposal):
    proposal = Proposal.objects.select_for_update().get(pk=proposal.pk)
    if proposal.proposer_id != user.pk or proposal.status != "pending":
        raise RuleError(_("This proposal cannot be withdrawn."))
    proposal.status = "withdrawn"
    proposal.save(update_fields=["status"])


@transaction.atomic
def decide(mine, proposal, accept):
    """The host team's answer. Accepting posts an ordinary day under the nonprofit, so the geofence, the rotating code and the coordinator's verification apply unchanged."""
    proposal = Proposal.objects.select_for_update().get(pk=proposal.pk)
    if proposal.host_id != mine.org_id or proposal.status != "pending":
        raise RuleError(_("This proposal is not waiting for you."))
    if not event_services.may_run_days(mine.role):
        raise RuleError(_("Your role cannot change volunteer days."))
    if accept:
        data = {name: getattr(proposal, name) for name in DAY_FIELDS}
        data["country"] = proposal.place_country
        proposal.event = event_services.create(mine, data, [])
    proposal.status = "accepted" if accept else "declined"
    proposal.decided_by, proposal.decided_at = mine.user, timezone.now()
    proposal.save()
    return proposal


def accept_risk(user, event):
    rules.check_adult(user)
    if not rules.risk_needed(event):
        raise RuleError(_("This day does not ask for a risk statement."))
    RiskAcceptance.objects.get_or_create(
        user=user, event=event, defaults={"text_version": texts.RISK_VERSION}
    )


@transaction.atomic
def report(user, event, note=""):
    """Hide a proposed day: the first report cancels it (so nothing lists it) and marks it hidden until staff restore it."""
    proposal = getattr(event, "proposal", None) if config.enabled() else None
    if proposal is None:
        raise RuleError(_("This day cannot be reported here."))
    EventReport.objects.get_or_create(
        event=event, reporter=user, defaults={"note": (note or "")[:300]}
    )
    if not proposal.hidden:
        proposal.hidden = True
        proposal.save(update_fields=["hidden"])
        event.status = "cancelled"
        event.save(update_fields=["status", "updated_at"])


def restore(proposal):
    """Staff show a hidden day again (the admin action)."""
    proposal.hidden = False
    proposal.save(update_fields=["hidden"])
    event = proposal.event
    if event is not None and not event.has_ended:
        event.status = "published"
        event.save(update_fields=["status", "updated_at"])


def visible(user, event):
    """False for a hidden day, except to its host team and the people already signed up."""
    proposal = getattr(event, "proposal", None)
    if proposal is None or not proposal.hidden:
        return True
    return user.is_authenticated and (
        orgs.role_of(user, event.org) is not None or event.signups.filter(user=user).exists()
    )


def queue(org):
    """The host's proposals that wait for an answer, oldest first, then the recent answered ones."""
    rows = Proposal.objects.filter(host=org).select_related("proposer", "business", "event")
    return rows.filter(Q(status="pending")).order_by("created_at"), rows.exclude(status="pending")[
        :20
    ]
