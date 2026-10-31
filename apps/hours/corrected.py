"""What a verified correction does to the entry it replaces (H3): that entry stops counting and stays in history, marked Corrected."""

from django.utils.translation import gettext as _

from apps.orgs.services import RuleError

from .models import HourAudit, HourEntry


def settle(entry, actor):
    """Called inside `services.decide` once `entry` is decided by `actor` (a user). A verified correction marks the entry it corrects as Corrected, with a trail line on it; a declined one changes nothing, so the old entry keeps counting."""
    if not entry.corrects_id or entry.status != "verified":
        return
    old = HourEntry.objects.select_for_update().get(pk=entry.corrects_id)
    if old.status != "verified":
        raise RuleError(_("The hours this corrects are no longer verified."))
    old.status = "corrected"
    old.save(update_fields=["status"])
    HourAudit.objects.create(
        entry=old, actor=actor, action="corrected", note=_("Replaced by the corrected hours.")
    )
