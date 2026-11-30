"""Hours a team member enters for a volunteer who is standing in front of them (P2 kiosk, P3 paper sheet): verified on the spot, by that team member, never by a rule."""

from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from . import notices, services
from .models import HourAudit
from .services import RuleError


def _name(user):
    """A team member's display name, never their address."""
    return user.display_name or _("a team member")


def _note(source, user):
    name = {"name": _name(user)}
    if source == "sheet":
        return _("Entered from the paper sheet by %(name)s.") % name
    return _("Entered at the team's check-in screen by %(name)s.") % name


def _guard(actor, event, volunteer):
    """The rules every team entry obeys: a deciding role of the day's own organization, never for oneself, only for a person who joined the day."""
    if event.org_id != actor.org_id:
        raise RuleError(_("This volunteer day belongs to another organization."))
    if not services.may_decide(actor.role):
        raise RuleError(_("Only owners, admins and coordinators can verify hours."))
    if volunteer.pk == actor.user_id:
        raise RuleError(_("You cannot decide your own hours. Another person on the team must."))
    if not event.signups.filter(user=volunteer).exists():
        raise RuleError(_("This person did not join the volunteer day."))


@transaction.atomic
def enter(actor, event, volunteer, window, source):
    """Record `window` (a `clock.Window`) as hours of `volunteer` at `event`, verified by `actor` (a Membership).

    Every limit of `services.log` applies, so a duplicate for the day is refused."""
    _guard(actor, event, volunteer)
    worked_on = window.starts_at.astimezone(event.tz).date()
    entry = services.log(volunteer, event.org, worked_on, window.minutes, "", event, window=window)
    entry.source, entry.status = source, "verified"
    entry.decided_by, entry.decided_at = actor.user, timezone.now()
    entry.save(update_fields=["source", "status", "decided_by", "decided_at"])
    note = _note(source, actor.user)
    HourAudit.objects.create(entry=entry, actor=actor.user, action="verified", note=note[:300])
    notices.decided(entry)
    return entry
