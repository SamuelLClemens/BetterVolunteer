"""Hours that come from a check-in: logged through the same integrity rules as hand-logged ones, then verified by a named rule or left for the team."""

from django.db import transaction
from django.utils import timezone

from . import services
from .models import AUTO_RULES, HourAudit

RULE_NAMES = dict(AUTO_RULES)


@transaction.atomic
def record(user, org, event, worked_on, minutes, source, rule="", flags=()):
    """Log the minutes of a check-in. With a `rule` the entry is verified on the spot and names that rule;
    without one it waits in the team's queue, and `flags` (readable reasons) say why it needs a person.

    Every limit in `services.log` applies, so a check-in can never exceed what a hand-logged entry could."""
    entry = services.log(user, org, worked_on, minutes, "", event)
    entry.source = source
    fields = ["source"]
    if rule:
        entry.status, entry.auto_rule, entry.decided_at = "verified", rule, timezone.now()
        fields += ["status", "auto_rule", "decided_at"]
        HourAudit.objects.create(entry=entry, actor=None, action="verified", note=RULE_NAMES[rule])
    elif flags:
        note = "; ".join(str(flag) for flag in flags)[:300]
        HourAudit.objects.create(entry=entry, actor=None, action="flagged", note=note)
    entry.save(update_fields=fields)
    return entry
