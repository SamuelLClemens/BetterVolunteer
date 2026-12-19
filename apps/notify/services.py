"""Notice rules: make a notice, list and read a member's own, the email choices and "Download my data". Every read is of one member's rows; nobody sees another member's notices."""

import logging
from collections import namedtuple
from functools import partial

from django.db import IntegrityError, transaction
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _

from apps.accounts import services as accounts

from . import kinds, mail
from .limits import limits
from .models import EmailOptOut, Notice, Recipient

logger = logging.getLogger(__name__)

# A notice as a page draws it: the row, its words and the page it leads to (None when the kind is gone).
Shown = namedtuple("Shown", "notice title body url")


def send(user_id, kind, key="", **facts):
    """Make the in-app notice and queue its email; the notice is made whatever the email does.

    `facts` are the few values the words are drawn from (a public name, a length, a date, an entry number), as text and
    numbers only. `key` names what the notice is about: a second notice of the same kind and key is not made, so a rule or job
    that runs twice tells the member once. Returns the notice, or None. Never raises into the rule that called it, and the
    email goes out only once the caller's transaction has committed.
    """
    chosen = kinds.get(kind)
    if chosen is None:
        raise ValueError(f"unknown notice kind {kind!r}")
    try:
        with transaction.atomic():
            notice = Notice.objects.create(
                user_id=user_id,
                kind=kind,
                key=key,
                facts=facts,
                email="queued" if chosen.email else "none",
            )
    except IntegrityError:
        return None  # the same notice already exists
    except Exception:
        logger.exception("could not make a %s notice", kind)
        return None
    if chosen.email:
        transaction.on_commit(partial(mail.deliver, notice.pk))
    return notice


def show(notice):
    """The notice in the active language. A kind that no longer exists, or facts that no longer fit, give a plain line."""
    kind = kinds.get(notice.kind)
    try:
        written = kind.write(notice.facts)
        return Shown(
            notice, written.title, written.body, reverse(written.link[0], kwargs=written.link[1])
        )
    except Exception as error:
        logger.warning("notice %s could not be written: %s", notice.pk, type(error).__name__)
        return Shown(notice, _("A notice"), "", None)


def recent(user):
    """The member's newest notices, as many as the page shows."""
    rows = Notice.objects.filter(user=user)[: limits().shown]
    return [show(notice) for notice in rows]


def unread_count(user):
    return Notice.objects.filter(user=user, read_at__isnull=True).count()


def mark_read(user, pk):
    """Mark one of the member's own notices read. False when it is not theirs (or does not exist): the caller answers 404."""
    if not Notice.objects.filter(user=user, pk=pk).exists():
        return False
    Notice.objects.filter(user=user, pk=pk, read_at__isnull=True).update(read_at=timezone.now())
    return True


def mark_all_read(user):
    return Notice.objects.filter(user=user, read_at__isnull=True).update(read_at=timezone.now())


def choices(user):
    """(kind, email on) for every kind that can email, in registered order. On until the member turns it off."""
    off = set(EmailOptOut.objects.filter(user=user).values_list("kind", flat=True))
    return [(kind, kind.slug not in off) for kind in kinds.emailing()]


@transaction.atomic
def save_choices(user, on_slugs):
    """Email is on for the kinds in `on_slugs` and off for the other registered kinds. The notice in the app stays either way."""
    for kind in kinds.emailing():
        if kind.slug in on_slugs:
            EmailOptOut.objects.filter(user=user, kind=kind.slug).delete()
        else:
            EmailOptOut.objects.get_or_create(user=user, kind=kind.slug)


def remember_language(user, language):
    if language:
        Recipient.objects.update_or_create(user=user, defaults={"language": language})


@accounts.exporter("notices")
def export(user):
    """Part of "Download my data": every notice (when, what, how it was emailed), and the kinds whose email is off."""
    language = Recipient.objects.filter(user=user).values_list("language", flat=True).first()
    return {
        "email_language": language,
        "email_off_for": sorted(
            EmailOptOut.objects.filter(user=user).values_list("kind", flat=True)
        ),
        "notices": [
            {
                "kind": row.kind,
                "created": row.created_at.isoformat(),
                "read": row.read_at.isoformat() if row.read_at else None,
                "email": row.email,
                "facts": row.facts,
            }
            for row in Notice.objects.filter(user=user).order_by("created_at", "id")
        ],
    }
