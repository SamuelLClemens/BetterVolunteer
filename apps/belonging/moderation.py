"""Staff decisions about reported chat messages (SO2): hide the message, hide the author's sending everywhere (the rule of MS1, `apps.messaging.hiding`), or mark the report reviewed. Nothing is deleted, the author is told nothing, and each decision settles the open reports it covers."""

from django.db import transaction
from django.utils import timezone

from apps.messaging import hiding

from .models import ChatMessage, ChatReport


def _settle(reports, staff, outcome):
    ChatReport.objects.filter(pk__in=[row.pk for row in reports], settled_at__isnull=True).update(
        settled_at=timezone.now(), outcome=outcome, settled_by=staff
    )


def hide_message(report, staff):
    """Hide the reported message from everyone but its author, and settle every open report about it as hidden."""
    with transaction.atomic():
        ChatMessage.objects.filter(pk=report.message_id, hidden_at__isnull=True).update(
            hidden_at=timezone.now(), hidden_by=staff
        )
        open_ones = ChatReport.objects.filter(message_id=report.message_id, settled_at__isnull=True)
        _settle(list(open_ones), staff, "hidden")


def hide_author(report, staff):
    """Hide the message and hold the author's sending everywhere (messages and chats). False when the author's account is gone."""
    author = report.message.author
    hide_message(report, staff)
    if author is None:
        return False
    hiding.hide(author, staff, reason=report.reason)
    return True


def reviewed(report, staff):
    """Settle one report as reviewed, with no action."""
    _settle([report], staff, "reviewed")
