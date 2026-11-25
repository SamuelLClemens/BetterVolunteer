"""The volunteer's side of RT1, and staff's: the volunteer answers a rating or red flag and may ask staff to review it once; staff keep it or remove it with words the volunteer reads. Nothing here changes what the nonprofit wrote."""

from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from apps.notify import services as notices
from apps.notify.kinds import APPEAL_DECIDED
from apps.orgs.services import RuleError

from . import config, records
from .models import VolunteerRecord


def _locked(user, record):
    """The record, locked, once it is known to be one this volunteer may read."""
    found = VolunteerRecord.objects.select_for_update(of=("self",)).filter(pk=record.pk).first()
    if found is None or found.volunteer_id != user.pk or not records.may_read(user, found):
        raise RuleError(_("This record cannot be changed."))
    return found


@transaction.atomic
def reply(user, record, text):
    """Save, replace or clear (empty text) the volunteer's answer. The nonprofit's team reads it beside the record."""
    found = _locked(user, record)
    words = text.strip()
    if len(words) > config.reply_max():
        raise RuleError(
            _("Keep your answer to %(count)d characters or fewer.") % {"count": config.reply_max()}
        )
    found.reply = words
    found.replied_at = timezone.now() if words else None
    found.save(update_fields=["reply", "replied_at"])
    return found


@transaction.atomic
def appeal(user, record):
    """Ask Better Volunteer staff to review a record. Once for each record: the request stands until staff decide it."""
    found = _locked(user, record)
    if found.appealed_at is not None:
        raise RuleError(_("You already asked staff to review this."))
    found.appealed_at = timezone.now()
    found.save(update_fields=["appealed_at"])
    return found


@transaction.atomic
def decide(staff, record, decision, note):
    """Staff keep a record ("upheld") or remove it ("removed") after the volunteer asked for a review. The note is what the volunteer reads; the volunteer is told. A removed record shows to nobody."""
    if not config.volunteer_ratings_enabled():
        raise RuleError(_("Ratings and red flags are switched off."))
    if not (staff.is_active and staff.is_staff):
        raise RuleError(_("Only staff decide a request for a review."))
    found = VolunteerRecord.objects.select_for_update(of=("self",)).filter(pk=record.pk).first()
    if found is None:
        raise RuleError(_("This record no longer exists."))
    if found.appealed_at is None:
        raise RuleError(_("The volunteer has not asked for a review."))
    if found.decision:
        raise RuleError(_("This request was already decided."))
    if decision not in ("upheld", "removed"):
        raise RuleError(_("Choose to keep the record or to remove it."))
    words = note.strip()
    if not words:
        raise RuleError(_("Write the reason the volunteer will read."))
    if len(words) > config.decision_note_max():
        raise RuleError(
            _("Keep the reason to %(count)d characters or fewer.")
            % {"count": config.decision_note_max()}
        )
    found.decision, found.decision_note = decision, words
    found.decided_at, found.decided_by = timezone.now(), staff
    found.save(update_fields=["decision", "decision_note", "decided_at", "decided_by"])
    notices.send(found.volunteer_id, APPEAL_DECIDED, key=f"d{found.pk}")
    return found
