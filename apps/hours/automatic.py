"""Hours that come from a check-in: logged through the same integrity rules as hand-logged ones, then verified by a named rule or left for the team."""

from django.db import transaction
from django.utils import timezone

from . import services
from .models import AUTO_RULES, HourAudit

RULE_NAMES = dict(AUTO_RULES)


@transaction.atomic
def record(user, org, event, worked_on, minutes, source, rule="", flags=(), window=None):
    """Log the minutes of a check-in. With a `rule` the entry is verified on the spot and names that rule;
    without one it waits in the team's queue, and `flags` (readable reasons) say why it needs a person.

    Every limit in `services.log` applies, so a check-in can never exceed what a hand-logged entry could. The `window` (H2) keeps the clock times the minutes began at; it is written here, after the limits, so it adds no refusal."""
    entry = services.log(user, org, worked_on, minutes, "", event)
    entry.source = source
    fields = ["source"]
    if window is not None:
        entry.starts_at, entry.ends_at, entry.tz = window
        fields += ["starts_at", "ends_at", "tz"]
    if rule:
        fields += _verified(entry, rule)
    elif flags:
        note = "; ".join(str(flag) for flag in flags)[:300]
        HourAudit.objects.create(entry=entry, actor=None, action="flagged", note=note)
    entry.save(update_fields=fields)
    return entry


def _verified(entry, rule):
    """Mark the entry verified by a named rule and write the trail line; the fields to save."""
    entry.status, entry.auto_rule, entry.decided_at = "verified", rule, timezone.now()
    HourAudit.objects.create(entry=entry, actor=None, action="verified", note=RULE_NAMES[rule])
    return ["status", "auto_rule", "decided_at"]


@transaction.atomic
def verify(entry, rule):
    """Verify a waiting, hand-logged entry by a named rule (H4: it sits inside a clean check-in). The same limits applied when it was logged; nobody decides it."""
    if entry.status != "pending":
        raise ValueError("only a waiting entry can be verified by a rule")
    entry.save(update_fields=_verified(entry, rule))
    return entry
