"""A member's posting limit (E3b): staff add a line that limits or frees a member; while limited, the member's new journal entries, reviews and messages do not go through (messages are kept for the sender but never delivered), and they are told only "you cannot post right now". Add-only; nothing is deleted. Enforced only while `restrictions_enabled` in data/safety.json is true (OFF, legal items 530 to 534)."""

from django.db import transaction
from django.utils.translation import gettext as _

from . import config
from .models import RestrictionLine


class RestrictionError(ValueError):
    """The change was refused; the message is safe to show to staff."""


def _newest(member):
    return RestrictionLine.objects.filter(member=member).first()


def is_set(member):
    """The newest line says limited, whatever the switch says (what staff see)."""
    line = _newest(member)
    return line is not None and line.restricted


def is_limited(user):
    """Whether the limit bites now: the switch is on and the newest line says limited."""
    if user is None or not config.settings().restrictions_enabled:
        return False
    return is_set(user)


def refusal():
    """The one sentence a limited member reads; it names no reason and no person."""
    return _("You cannot post right now.")


@transaction.atomic
def set_limit(member, restricted, reason, by, note=""):
    """Limit or free a member: add the line. A repeat of the current state adds nothing and returns None."""
    allowed = config.settings().reasons if restricted else config.settings().restore_reasons
    if reason not in allowed:
        raise RestrictionError(_("Choose a reason from the list."))
    if member.pk == getattr(by, "pk", None):
        raise RestrictionError(_("Staff cannot limit themselves."))
    if is_set(member) == restricted:
        return None
    return RestrictionLine.objects.create(
        member=member,
        restricted=restricted,
        reason=reason,
        note=config.clean_note(note),
        by=by,
    )


def limited_ids():
    """The ids of the members whose newest line says limited, for the admin's lists."""
    from django.db.models import Max

    newest = RestrictionLine.objects.order_by().values("member").annotate(last=Max("id"))
    return RestrictionLine.objects.filter(
        pk__in=newest.values("last"), restricted=True
    ).values_list("member_id", flat=True)
