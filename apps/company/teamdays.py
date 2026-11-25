"""Team days (slice BZ2; legal item 177): a business's team asks a nonprofit to take its colleagues on one volunteer day the nonprofit already published, and the nonprofit's team accepts or declines. The business is named only to the nonprofit's team and to its own colleagues, never on a public page. Accepting holds no places: colleagues sign up on the day's page like anyone."""

from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from apps.events import services as days
from apps.orgs import services as orgs

from . import config
from .models import TeamDay

CHOICES = 40  # days offered when a business picks one


def may_propose(user, business):
    return (
        business.kind == "business"
        and business.is_approved
        and orgs.may_edit(orgs.role_of(user, business))
    )


def may_decide(role):
    """Owners, admins and coordinators of the nonprofit, who also run its days."""
    return days.may_run_days(role)


def choices(business):
    """Upcoming open days of approved nonprofits in the business's country that it has not asked about (a withdrawn request may be asked again, a declined one not)."""
    asked = TeamDay.objects.filter(business=business).exclude(state="withdrawn").values("event_id")
    return list(
        days.upcoming()
        .filter(status="published", country=business.country, org__kind="nonprofit")
        .exclude(pk__in=asked)[:CHOICES]
    )


def propose(user, business, event_id, expected):
    """Ask for a day. Raises a RuleError with a sentence when a rule stops it."""
    if not may_propose(user, business):
        raise orgs.RuleError(
            _("Only an owner or admin of an approved business can ask for a team day.")
        )
    current = config.settings()
    try:
        expected = int(expected)
    except (TypeError, ValueError):
        expected = 0
    if not 1 <= expected <= current.team_day_max_expected:
        raise orgs.RuleError(
            _("Say how many colleagues you hope to bring, from 1 to %(most)d.")
            % {"most": current.team_day_max_expected}
        )
    day = next((row for row in choices(business) if row.pk == _number(event_id)), None)
    if day is None:
        raise orgs.RuleError(_("Choose one of the open volunteer days in the list."))
    if day.spots_left is not None and expected > day.spots_left:
        raise orgs.RuleError(
            _("Only %(left)d places are left on that day.") % {"left": day.spots_left}
        )
    waiting = TeamDay.objects.filter(business=business, state="proposed").count()
    if waiting >= current.open_team_days:
        raise orgs.RuleError(_("Wait for some of your requests to be answered first."))
    again = TeamDay.objects.filter(business=business, event=day, state="withdrawn").first()
    if again is None:
        return TeamDay.objects.create(business=business, event=day, expected=expected)
    again.state, again.expected, again.decided_at, again.decided_by = (
        "proposed",
        expected,
        None,
        None,
    )
    again.save(update_fields=["state", "expected", "decided_at", "decided_by"])
    return again


def _number(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def withdraw(user, business, pk):
    """Take a waiting or accepted request back."""
    if not may_propose(user, business):
        raise orgs.RuleError(
            _("Only an owner or admin of an approved business can withdraw a team day.")
        )
    TeamDay.objects.filter(pk=pk, business=business, state__in=("proposed", "accepted")).update(
        state="withdrawn", decided_at=timezone.now()
    )


def decide(user, nonprofit, pk, accept):
    """Accept or decline a waiting request for one of the nonprofit's days that has not ended."""
    if nonprofit.kind != "nonprofit" or not may_decide(orgs.role_of(user, nonprofit)):
        raise orgs.RuleError(_("Only an owner, admin or coordinator can answer a team day."))
    with transaction.atomic():
        row = (
            TeamDay.objects.select_for_update(of=("self",))
            .filter(
                pk=pk, event__org=nonprofit, state="proposed", event__ends_at__gt=timezone.now()
            )
            .first()
        )
        if row is None:
            raise orgs.RuleError(_("That request is no longer waiting for an answer."))
        row.state = "accepted" if accept else "declined"
        row.decided_at, row.decided_by = timezone.now(), user
        row.save(update_fields=["state", "decided_at", "decided_by"])
    return row


def inbox(nonprofit):
    """The nonprofit's requests: those waiting, then accepted days still to come."""
    now = timezone.now()
    rows = TeamDay.objects.filter(event__org=nonprofit, event__ends_at__gt=now).select_related(
        "business", "event"
    )
    waiting = list(rows.filter(state="proposed").order_by("event__starts_at"))
    accepted = list(rows.filter(state="accepted").order_by("event__starts_at"))
    return waiting, accepted


def waiting_count(nonprofit):
    return TeamDay.objects.filter(
        event__org=nonprofit, state="proposed", event__ends_at__gt=timezone.now()
    ).count()


def for_business(business):
    """The business's requests that matter now: waiting and accepted days still to come, and answers to the last ones."""
    now = timezone.now()
    return list(
        TeamDay.objects.filter(business=business)
        .filter(event__ends_at__gt=now)
        .select_related("event", "event__org")
        .order_by("event__starts_at")
    )


def upcoming_accepted(business):
    """The accepted days still to come, for the business's colleagues."""
    return [row for row in for_business(business) if row.state == "accepted"]
