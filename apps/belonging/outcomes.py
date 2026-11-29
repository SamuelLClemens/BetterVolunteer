"""The number a nonprofit's team reports for a finished day (SO2): one number and what it counts ("600", "meals packed"), shown in each volunteer's recap and in the calm list of people who follow the nonprofit. Better Volunteer does not check it, so every page says the team reports it. Only owners, admins and coordinators of the nonprofit that runs the day may record it, and only once the day has ended."""

import re

from django.utils.translation import gettext as _

from apps.events import services as events
from apps.orgs.services import RuleError

from . import config
from .models import DayOutcome

WEB_ADDRESS = re.compile(r"https?:|www\.|://", re.IGNORECASE)  # a label is words, never a link


def _require(role, org, event):
    if not config.recaps_enabled():
        raise RuleError(_("Recaps are switched off."))
    if not events.runs_days(org) or event.org_id != org.pk or not events.may_run_days(role):
        raise RuleError(_("Only the owners, admins and coordinators of the nonprofit can do this."))


def record(actor, role, org, event, count, what):
    """Record or change the number for a finished day. Raises RuleError with words for the person."""
    _require(role, org, event)
    if not event.has_ended:
        raise RuleError(_("You can add what a day came to once the day has ended."))
    what = " ".join((what or "").split())
    if not what:
        raise RuleError(_("Say what the number counts, for example: meals packed."))
    if len(what) > config.outcome_label_max():
        raise RuleError(
            _("What the number counts has at most %(count)d characters.")
            % {"count": config.outcome_label_max()}
        )
    if WEB_ADDRESS.search(what):
        raise RuleError(_("Write words only: a web address cannot go here."))
    try:
        number = int(str(count).strip())
    except ValueError:
        raise RuleError(_("Enter the number with digits only.")) from None
    if not 1 <= number <= config.outcome_count_max():
        raise RuleError(
            _("The number is between 1 and %(max)d.") % {"max": config.outcome_count_max()}
        )
    found, _made = DayOutcome.objects.update_or_create(
        event=event, defaults={"count": number, "what": what, "recorded_by": actor}
    )
    return found


def remove(role, org, event):
    """Take the number away again."""
    _require(role, org, event)
    DayOutcome.objects.filter(event=event).delete()
