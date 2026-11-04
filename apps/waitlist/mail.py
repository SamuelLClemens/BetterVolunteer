"""The confirmation email: counted in the notice email day (apps/notify) against the list's own ceiling, written in the person's language, and never raising into the page. Sign-in emails never come through here."""

import hashlib
import logging
import secrets

from django.conf import settings as django_settings
from django.core.mail import EmailMessage
from django.db import transaction
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone, translation
from django.utils.translation import gettext

from apps.notify import mail as notices
from apps.notify.limits import base_url
from apps.notify.models import EmailDay

from . import config
from .models import Entry

logger = logging.getLogger(__name__)
SENT, CEILING, FAILED, SKIPPED = "sent", "ceiling", "failed", "skipped"


def hash_token(token):
    return hashlib.sha256(token.encode()).hexdigest()


def reserve():
    """Take one of today's emails if the day's shared count is under the list's ceiling; the day's row is locked so two entries at once cannot both take the last one. A refusal is not added to the notices' "skipped" count: the entry stays pending."""
    with transaction.atomic():
        EmailDay.objects.get_or_create(day=notices.today())
        day = EmailDay.objects.select_for_update().get(day=notices.today())
        if day.sent >= config.ceiling():
            return False
        day.sent += 1
        day.save(update_fields=["sent"])
        return True


def compose(entry, token):
    """One plain-text message in the language the person chose (English when the site does not offer it)."""
    offered = {code for code, _name in django_settings.LANGUAGES}
    language = entry.language if entry.language in offered else django_settings.LANGUAGE_CODE
    with translation.override(language):
        context = {
            "confirm_url": base_url() + reverse("waitlist:confirm", kwargs={"token": token}),
            "remove_url": base_url() + reverse("waitlist:remove"),
        }
        text = render_to_string("waitlist/email/confirm.txt", context).strip()
        subject = django_settings.ACCOUNT_EMAIL_SUBJECT_PREFIX + gettext(
            "Confirm your place on the waiting list"
        )
    return EmailMessage(subject, text, django_settings.DEFAULT_FROM_EMAIL, [entry.email])


def _claim(entry, token):
    """One UPDATE decides who sends: the row must be unconfirmed and not yet sent. The link works from this moment."""
    return Entry.objects.filter(
        pk=entry.pk, confirmed_at__isnull=True, confirm_sent_at__isnull=True
    ).update(confirm_sent_at=timezone.now(), token_hash=hash_token(token))


def _release(entry):
    Entry.objects.filter(pk=entry.pk, confirmed_at__isnull=True).update(
        confirm_sent_at=None, token_hash=""
    )


def send_confirmation(entry):
    """Send the entry's confirmation if the ceiling has room, else leave it pending. Returns SENT, CEILING, FAILED or SKIPPED (already sent or confirmed)."""
    token = secrets.token_urlsafe(32)
    claimed = False
    try:
        claimed = bool(_claim(entry, token))
        if not claimed:
            return SKIPPED
        if not reserve():
            _release(entry)
            return CEILING
        try:
            compose(entry, token).send()
        except Exception:
            notices.give_back()
            raise
        return SENT
    except Exception:
        logger.exception("waiting list: the confirmation email was not sent")
        if claimed:
            _release(entry)
        return FAILED
