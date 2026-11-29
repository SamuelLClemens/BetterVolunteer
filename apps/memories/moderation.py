"""Staff decisions about reported entries (JR1): hide the entry (its author still sees it, nobody else does, and its photos stop being served to others) or mark the report reviewed. Nothing is deleted and the author is told nothing; each decision settles the open reports it covers."""

from django.db import transaction
from django.utils import timezone

from .models import Entry, EntryReport


def hide_entry(report, staff):
    """Hide the reported entry and settle every open report about it as hidden."""
    with transaction.atomic():
        Entry.objects.filter(pk=report.entry_id, hidden_at__isnull=True).update(
            hidden_at=timezone.now(), hidden_by=staff
        )
        EntryReport.objects.filter(entry_id=report.entry_id, settled_at__isnull=True).update(
            settled_at=timezone.now(), outcome="hidden", settled_by=staff
        )


def reviewed(report, staff):
    """Settle one report as reviewed, with no action."""
    EntryReport.objects.filter(pk=report.pk, settled_at__isnull=True).update(
        settled_at=timezone.now(), outcome="reviewed", settled_by=staff
    )
