"""Reporting a profile or an image (E3a): the one rule `file`. Whatever the outcome (recorded, a repeat, your own, something you cannot see, something that does not exist) the caller answers the same neutral thanks, so a report cannot be used to find out what exists. The daily limit counts every send for the same reason."""

from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from apps.media import services as media
from apps.profiles import services as profiles

from . import config
from .models import IMAGE, PROFILE, Report, ReportDay


class Refused(ValueError):
    """The send itself is wrong (no reason from the list); the message is safe to show the reporter."""


class TooMany(Exception):
    """The member has sent the most reports we take in one UTC day."""


def file(user, kind, ref, reason, note=""):
    """Report the profile with handle `ref` (kind "profile") or the image with key `ref` (kind "image") for staff to read.

    Returns True when a new report was recorded. A repeat from the same member, a member's own item, an item the reporter could not see and one that does not exist all return False and change nothing. Raises `Refused` for a reason outside the list and `TooMany` over the daily limit; both are decided before anything about the item is looked up.
    """
    if reason not in config.settings().reasons:
        raise Refused(_("Choose a reason."))
    _count(user)
    item = _find(user, kind, ref)
    if item is None or _owner_id(item) == user.pk:
        return False
    _row, created = Report.objects.get_or_create(
        reporter=user,
        **{kind: item},
        defaults={"kind": kind, "reason": reason, "note": config.clean_note(note)},
    )
    return created


@transaction.atomic
def _count(user):
    """Count this send against the member's day, in turn with their other sends."""
    get_user_model().objects.select_for_update().get(pk=user.pk)
    row, _created = ReportDay.objects.get_or_create(user=user, day=timezone.now().date())
    if row.count >= config.settings().reports_per_day:
        raise TooMany
    row.count += 1
    row.save(update_fields=["count"])


def _find(user, kind, ref):
    """The item this member could see, or None. Seeing is the same rule that serves the item (hidden ones included)."""
    if kind == PROFILE:
        profile = profiles.find(ref) if isinstance(ref, str) else None
        return profile if profile is not None and profiles.can_view(user, profile) else None
    if kind == IMAGE:
        return media.find(ref, user)
    raise ValueError(f"unknown kind {kind!r}")


def _owner_id(item):
    return item.user_id if item._meta.model_name == PROFILE else item.owner_id
