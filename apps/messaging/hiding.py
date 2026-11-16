"""Hiding a member's sending (MS1): staff hold every message a member sent, from every recipient, now and later; add-only lines record who did it and when; staff settle message reports here. Nothing is deleted, and the sender sees no difference."""

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Max
from django.utils import timezone

from .models import Message, MessageReport, SendingLine


def hidden_ids():
    """The ids of the members whose sending is hidden now: the newest line of each member decides."""
    newest = SendingLine.objects.order_by().values("member").annotate(last=Max("id")).values("last")
    return SendingLine.objects.filter(id__in=newest, hidden=True).values_list("member", flat=True)


def is_hidden(user):
    line = (
        SendingLine.objects.filter(member=user)
        .order_by("-id")
        .values_list("hidden", flat=True)
        .first()
    )
    return bool(line)


def hidden_members():
    """The members whose sending is hidden now, for the staff queue."""
    return get_user_model().objects.filter(pk__in=hidden_ids()).order_by("pk")


def hide(member, staff, reason=""):
    """Hold the member's sending. A line says hidden (only when they were not already), and every message they sent that a recipient could read is held. Returns how many were held."""
    with transaction.atomic():
        if not is_hidden(member):
            SendingLine.objects.create(member=member, hidden=True, reason=reason[:24], by=staff)
        return Message.objects.filter(sender=member, delivered=True).update(delivered=False)


def show(member, staff):
    """Let the member's new messages through again. Messages held while hidden stay held, as they do after a block."""
    if is_hidden(member):
        SendingLine.objects.create(member=member, hidden=False, by=staff)


def open_reports():
    """The reports staff have not settled, oldest first, with the reported message, its sender and its reporter."""
    return (
        MessageReport.objects.filter(settled_at__isnull=True)
        .select_related("message", "message__sender", "reporter")
        .order_by("created_at", "id")
    )


def settle(report, staff, outcome):
    """Settle one report as "hidden" or "reviewed". A report already settled keeps its first outcome."""
    MessageReport.objects.filter(pk=report.pk, settled_at__isnull=True).update(
        settled_at=timezone.now(), outcome=outcome, settled_by=staff
    )


def hide_for_report(report, staff):
    """Hide the sending of the member who wrote the reported message and settle every open report about that member as hidden. False when the sender's account is gone: nothing to hide."""
    sender = report.message.sender
    if sender is None:
        return False
    with transaction.atomic():
        hide(sender, staff, reason=report.reason)
        MessageReport.objects.filter(settled_at__isnull=True, message__sender=sender).update(
            settled_at=timezone.now(), outcome="hidden", settled_by=staff
        )
    return True
