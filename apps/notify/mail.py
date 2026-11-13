"""The email side of a notice: skip it for a kind the member switched off, keep to the day's ceiling, send it in the member's language and record what happened. Sign-in emails never come through here."""

import logging
from datetime import UTC, datetime

from django.conf import settings
from django.core.mail import EmailMessage
from django.db import transaction
from django.db.models import F
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone, translation

from . import kinds
from .limits import base_url, limits
from .models import EmailDay, EmailOptOut, Notice, Recipient

logger = logging.getLogger(__name__)


def today():
    """The UTC day Resend counts its limit by."""
    return datetime.now(UTC).date()


def language_of(user_id):
    """The language the member last used, if the site still offers it."""
    code = Recipient.objects.filter(user_id=user_id).values_list("language", flat=True).first()
    offered = {offered for offered, _name in settings.LANGUAGES}
    return code if code in offered else settings.LANGUAGE_CODE


def reserve():
    """Take one of today's emails. False when the ceiling is reached (the skip is counted). The day's row is locked, so two notices at once cannot both take the last one."""
    with transaction.atomic():
        EmailDay.objects.get_or_create(day=today())
        day = EmailDay.objects.select_for_update().get(day=today())
        if day.sent >= limits().emails_per_day:
            day.skipped += 1
            day.save(update_fields=["skipped"])
            return False
        day.sent += 1
        day.save(update_fields=["sent"])
        return True


def give_back():
    """The mail server refused a reserved email: it does not count as sent."""
    EmailDay.objects.filter(day=today()).update(sent=F("sent") - 1, failed=F("failed") + 1)


def compose(notice, kind, address):
    """The message in the member's language: the title, the words, the page and the link to their choices."""
    with translation.override(language_of(notice.user_id)):
        written = kind.write(notice.facts)
        name, kwargs = written.link
        context = {
            "title": written.title,
            "body": written.body,
            "url": base_url() + reverse(name, kwargs=kwargs),
            "choices_url": base_url() + reverse("notify:preferences"),
            "stop_url": base_url() + reverse(written.stop[0], kwargs=written.stop[1])
            if written.stop
            else "",
        }
        text = render_to_string("notify/email/notice.txt", context).strip()
    subject = settings.ACCOUNT_EMAIL_SUBJECT_PREFIX + " ".join(str(written.title).split())
    headers = {}
    if context[
        "stop_url"
    ]:  # one-click unsubscribe (RFC 8058): the page stops it with a POST and needs no sign-in
        headers = {
            "List-Unsubscribe": f"<{context['stop_url']}>",
            "List-Unsubscribe-Post": "List-Unsubscribe=One-Click",
        }
    return EmailMessage(subject, text, settings.DEFAULT_FROM_EMAIL, [address], headers=headers)


def finish(notice, state):
    Notice.objects.filter(pk=notice.pk).update(
        email=state, emailed_at=timezone.now() if state == "sent" else None
    )


def deliver(notice_id):
    """Email one notice if its kind sends email, the member has not turned it off and today's ceiling allows.

    Runs once the notice is saved and never raises into the rule that made it: whatever goes wrong here is logged and
    the notice stays in the app. An email skipped or refused is not tried again, so the day's count can never pass the ceiling.
    """
    try:
        _deliver(notice_id)
    except Exception:
        logger.exception("notice %s: the email step failed", notice_id)


def _deliver(notice_id):
    claimed = Notice.objects.filter(pk=notice_id, email="queued").update(email="sending")
    if not claimed:
        return  # already handled
    notice = Notice.objects.select_related("user").get(pk=notice_id)
    kind = kinds.get(notice.kind)
    if kind is None or not kind.email:
        return finish(notice, "none")
    if EmailOptOut.objects.filter(user_id=notice.user_id, kind=notice.kind).exists():
        return finish(notice, "opted_out")
    if not notice.user.is_active or not notice.user.email:
        return finish(notice, "failed")
    if not reserve():
        logger.warning("notice %s: email skipped, the day's ceiling is reached", notice.pk)
        return finish(notice, "over_ceiling")
    try:
        compose(notice, kind, notice.user.email).send()
    except Exception:
        give_back()
        logger.exception("notice %s: the email was refused", notice.pk)
        return finish(notice, "failed")
    finish(notice, "sent")
