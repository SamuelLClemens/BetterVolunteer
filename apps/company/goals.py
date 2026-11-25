"""Team challenges and paid volunteer time (slice BZ2; legal item 175): a business sets its team a goal of verified hours between two days, and states how many paid volunteer hours a year it offers each colleague. The site shows both next to the counted hours; it enforces nothing and records no pay."""

from datetime import date, timedelta

from django.utils import timezone
from django.utils.translation import gettext as _

from apps.orgs import services as orgs

from . import config
from .models import Challenge, Policy

NAME_MAX = 60
LONGEST = 400  # days a challenge may last
MOST_HOURS = 1_000_000


def may_set(user, business):
    return (
        business.kind == "business"
        and business.is_approved
        and orgs.may_edit(orgs.role_of(user, business))
    )


def _whole(text, low, high, sentence):
    try:
        value = int(str(text).strip())
    except (TypeError, ValueError):
        raise orgs.RuleError(sentence) from None
    if not low <= value <= high:
        raise orgs.RuleError(sentence)
    return value


def set_time_off(user, business, hours):
    """State the paid volunteer hours a year (0 removes the statement)."""
    if not may_set(user, business):
        raise orgs.RuleError(_("Only an owner or admin of an approved business can change this."))
    most = config.settings().vto_max_hours
    value = _whole(
        hours, 0, most, _("Type a whole number of hours from 0 to %(most)d.") % {"most": most}
    )
    Policy.objects.update_or_create(business=business, defaults={"vto_hours": value})
    return value


def time_off(business):
    policy = Policy.objects.filter(business=business).first()
    return policy.vto_hours if policy else 0


def add_challenge(user, business, name, goal_hours, starts_on, ends_on):
    """Start a challenge: a name, a goal in whole hours and two days (ISO text)."""
    if not may_set(user, business):
        raise orgs.RuleError(
            _("Only an owner or admin of an approved business can set a challenge.")
        )
    name = (name or "").strip()
    if not 3 <= len(name) <= NAME_MAX:
        raise orgs.RuleError(
            _("Give the challenge a name of 3 to %(most)d letters.") % {"most": NAME_MAX}
        )
    goal = _whole(goal_hours, 1, MOST_HOURS, _("Type the goal as a whole number of hours."))
    try:
        first, last = date.fromisoformat(starts_on), date.fromisoformat(ends_on)
    except (TypeError, ValueError):
        raise orgs.RuleError(_("Choose a first and a last date.")) from None
    if last < first:
        raise orgs.RuleError(_("The last date comes before the first."))
    if last - first > timedelta(days=LONGEST):
        raise orgs.RuleError(_("A challenge lasts at most %(days)d days.") % {"days": LONGEST})
    running = Challenge.objects.filter(business=business, ends_on__gte=timezone.localdate()).count()
    if running >= config.settings().live_challenges:
        raise orgs.RuleError(_("Remove or wait out a running challenge before starting another."))
    return Challenge.objects.create(
        business=business, name=name, goal_hours=goal, starts_on=first, ends_on=last
    )


def remove_challenge(user, business, pk):
    if not may_set(user, business):
        raise orgs.RuleError(
            _("Only an owner or admin of an approved business can remove a challenge.")
        )
    Challenge.objects.filter(pk=pk, business=business).delete()
