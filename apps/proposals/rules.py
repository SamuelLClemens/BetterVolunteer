"""The rules of event proposals (slice EV1): who may propose, to whom, and when a person may join a proposed day. Everything is a no-op while the switch is off, and a day that never came from a proposal is never touched."""

from django.utils.translation import gettext as _

from apps.events import services as event_services
from apps.levels import services as levels
from apps.orgs.models import Membership, Organization
from apps.orgs.services import RuleError

from . import config
from .models import Proposal, RiskAcceptance


def businesses_of(user):
    """The listed (approved) businesses whose team this person may speak for."""
    ids = Membership.objects.filter(
        user=user,
        org__kind="business",
        org__status="approved",
        role__in=event_services.RUNNERS,
    ).values("org_id")
    return Organization.objects.filter(pk__in=ids).order_by("name")


def hosts():
    """The claimed nonprofits that may host a proposed day."""
    return Organization.objects.filter(kind="nonprofit", status="approved").order_by("name")


def check_adult(user):
    if user.adult_confirmed_at is None:
        raise RuleError(_("Confirm that you are 18 or older before you take part in this."))


def may_propose(user, business=None):
    """Raise unless this person may send a proposal, as themselves (an Active adult volunteer) or for a listed business they speak for."""
    check_adult(user)
    if business is not None:
        if not businesses_of(user).filter(pk=business.pk).exists():
            raise RuleError(_("You cannot propose a day for this business."))
    elif not levels.membership(user).active:
        raise RuleError(_("Proposing a day opens once you are an Active member."))
    waiting = Proposal.objects.filter(proposer=user, status="pending").count()
    if waiting >= config.max_open():
        raise RuleError(
            _("You already have %(count)d proposals waiting. Withdraw one or wait for an answer.")
            % {"count": config.max_open()}
        )


def risk_needed(event):
    """True when this day came from a proposal and the switch is on (the only days that ask for a risk tick)."""
    return config.enabled() and Proposal.objects.filter(event=event).exists()


def ticked(user, event):
    return RiskAcceptance.objects.filter(user=user, event=event).exists()


def check_join(user, event):
    """Refuse joining a proposed day to a person under 18 (not confirmed) or one who has not ticked the risk statement."""
    if not risk_needed(event):
        return
    check_adult(user)
    if not ticked(user, event):
        raise RuleError(_("Read and tick the risk statement before you join this day."))
