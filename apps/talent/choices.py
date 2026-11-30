"""A member's own talent choices (TL1): whether employers or nonprofits may find them, which professional parts each side sees, and whether the area and the name show. Every flag starts off, a minor can turn none on, and a side whose switch is off keeps its flag as it was."""

import secrets

from apps.professional import parts
from apps.quests import minors

from . import config
from .models import Openness


def new_ref():
    return secrets.token_urlsafe(16)


def of(user):
    """The member's row, or an unsaved one with every flag off."""
    row = Openness.objects.filter(user=user).first()
    return row or Openness(user=user, ref="")


def _parts(asked):
    """Only keys of parts that may show now, in the fixed order."""
    asked = set(asked)
    return [key for key in parts.available() if key in asked]


def save(user, *, work, nonprofits, employer_parts, nonprofit_parts, share_area, show_name):
    """Store the member's choices. A minor's flags are always stored off. A flag whose switch is off is left as it was. Turning a flag off gives the member a new reference."""
    row = of(user)
    was_open = (row.open_to_work, row.open_to_nonprofits)
    minor = minors.is_minor(user)
    if config.employer_search_enabled():
        row.open_to_work = bool(work) and not minor
        row.employer_parts = _parts(employer_parts)
    if config.nonprofit_search_enabled():
        row.open_to_nonprofits = bool(nonprofits) and not minor
        row.nonprofit_parts = _parts(nonprofit_parts)
    row.share_area = bool(share_area)
    row.show_name = bool(show_name)
    closed = (was_open[0] and not row.open_to_work) or (was_open[1] and not row.open_to_nonprofits)
    if not row.ref or closed:
        row.ref = new_ref()
    row.save()
    return row


def parts_for(row, side):
    """The parts this member shows to one side, limited to those that may show now."""
    chosen = row.employer_parts if side == config.EMPLOYER else row.nonprofit_parts
    return _parts(chosen or [])


def is_open(row, side):
    return bool(row.open_to_work if side == config.EMPLOYER else row.open_to_nonprofits)
