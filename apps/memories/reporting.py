"""Reports about the words of a shared entry (JR1). A member reports an entry they can see; our team reads it in the admin and hides the entry or marks it reviewed (`moderation`). The author is told nothing. A repeat changes nothing, and the answer is the same whether the entry exists, is theirs or is hidden from them. A photo is reported through the image report of `apps.safety`."""

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.safety import config as safety_config

from . import rules
from .models import EntryReport


class TooMany(Exception):
    """The member has sent the most reports we take in one day."""


class Refused(ValueError):
    """The reason is not on the list."""


def file(user, entry, reason, note=""):
    """Record the report. True when a new one was recorded; False for a repeat, the member's own entry or one they cannot see."""
    if reason not in safety_config.settings().reasons:
        raise Refused
    today = timezone.now().date()
    sent = EntryReport.objects.filter(reporter=user, created_at__date=today).count()
    if sent >= safety_config.settings().reports_per_day:
        raise TooMany
    if entry.user_id == user.pk or not rules.may_view(user, entry):
        return False
    try:
        with transaction.atomic():
            EntryReport.objects.create(
                entry=entry, reporter=user, reason=reason, note=safety_config.clean_note(note)
            )
    except IntegrityError:
        return False
    return True
