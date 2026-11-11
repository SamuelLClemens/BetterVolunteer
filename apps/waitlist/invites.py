"""Invitations from the waiting list (slice L9): pick the next confirmed addresses by country, city and language, give each an invitation with a one-click link that expires, and email it within the day's ceiling. The invitation row stays after the link expires or is used."""

import logging
import secrets
from datetime import timedelta

from django.conf import settings as django_settings
from django.core.mail import EmailMessage
from django.db.models import Exists, OuterRef, Q
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone, translation
from django.utils.translation import gettext

from apps.accounts.models import Invitation
from apps.notify import mail as notices
from apps.notify.limits import base_url

from . import config
from .mail import hash_token, reserve
from .models import Entry

logger = logging.getLogger(__name__)
INVITED, CEILING, FAILED, SKIPPED = "invited", "ceiling", "failed", "skipped"


def _open():
    """An invitation that still works: it never expires (added by hand) or its expiry is ahead."""
    return Q(expires_at__isnull=True) | Q(expires_at__gt=timezone.now())


def eligible():
    """Confirmed addresses with no account and no working invitation, in the order they confirmed: the people "Invite next N" takes."""
    working = Invitation.objects.filter(email=OuterRef("email")).filter(_open())
    return (
        Entry.objects.filter(confirmed_at__isnull=False, joined_at__isnull=True)
        .annotate(has_invitation=Exists(working))
        .filter(has_invitation=False)
        .order_by("confirmed_at", "pk")
    )


def pick(count, country="", city="", language=""):
    """The next `count` eligible entries, narrowed by country, city (any letter case) and language when given."""
    rows = eligible()
    if country:
        rows = rows.filter(country=country)
    if city:
        rows = rows.filter(city__iexact=city.strip())
    if language:
        rows = rows.filter(language=language)
    return list(rows[: max(0, min(count, config.settings().invite_batch_max))])


def find(token):
    """The invitation a link belongs to (working or not), or None. Looking changes nothing: mail scanners open links."""
    if not token:
        return None
    return Invitation.objects.filter(token_hash=hash_token(token)).first()


def compose(entry, token, expires_at):
    """One plain-text message in the language the person chose (English when the site does not offer it)."""
    offered = {code for code, _name in django_settings.LANGUAGES}
    language = entry.language if entry.language in offered else django_settings.LANGUAGE_CODE
    with translation.override(language):
        context = {
            "join_url": base_url() + reverse("waitlist:invited", kwargs={"token": token}),
            "days": config.settings().invite_expires_days,
        }
        text = render_to_string("waitlist/email/invite.txt", context).strip()
        subject = django_settings.ACCOUNT_EMAIL_SUBJECT_PREFIX + gettext(
            "You can join Better Volunteer now"
        )
    return EmailMessage(subject, text, django_settings.DEFAULT_FROM_EMAIL, [entry.email])


def invite(entry):
    """Invite one entry if the day's ceiling has room: a fresh secret replaces any old one, the email goes out, and only then is the entry marked invited. Returns INVITED, CEILING or FAILED."""
    if not reserve():
        return CEILING
    token = secrets.token_urlsafe(32)
    now = timezone.now()
    expires_at = now + timedelta(days=config.settings().invite_expires_days)
    row, _created = Invitation.objects.update_or_create(
        email=entry.email,
        defaults={
            "token_hash": hash_token(token),
            "expires_at": expires_at,
            "sent_at": None,
            "claimed_at": None,
            "note": f"Waiting list: {entry.get_door_display()}, {entry.country}",
        },
    )
    try:
        compose(entry, token, expires_at).send()
    except Exception:
        logger.exception("waiting list: the invitation email was not sent")
        notices.give_back()
        Invitation.objects.filter(pk=row.pk).update(token_hash="", expires_at=now)
        return FAILED
    Invitation.objects.filter(pk=row.pk).update(sent_at=timezone.now())
    Entry.objects.filter(pk=entry.pk).update(invited_at=timezone.now())
    return INVITED


def invite_all(entries):
    """Invite each entry in turn until the day's ceiling is used. Returns {"invited", "failed", "waiting", "skipped"}: `waiting` entries were not tried because the ceiling was reached (they stay eligible for the next run)."""
    done = {"invited": 0, "failed": 0, "waiting": 0, "skipped": 0}
    ok = set(eligible().filter(pk__in=[e.pk for e in entries]).values_list("pk", flat=True))
    for position, entry in enumerate(entries):
        if entry.pk not in ok:
            done["skipped"] += 1
            continue
        result = invite(entry)
        if result == CEILING:
            done["waiting"] = sum(1 for e in entries[position:] if e.pk in ok)
            return done
        done["invited" if result == INVITED else "failed"] += 1
    return done


def claimed(email):
    """An account was made for this address: the invitation is used (its row stays)."""
    Invitation.objects.filter(email=email.strip().lower(), claimed_at__isnull=True).update(
        claimed_at=timezone.now()
    )
