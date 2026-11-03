"""Consent to location checks (H4): a person agrees once to the wording below before the first position is used; without it check-in still works, no position is read or kept, and the hours go to the team."""

from django.db import transaction

from apps.accounts import services as accounts

from .models import LocationConsent

TEXT_VERSION = "1"  # raise it when the consent screen's wording changes, so people are asked again


def has(user):
    """Whether this person agreed to the current wording."""
    return LocationConsent.objects.filter(user=user, text_version=TEXT_VERSION).exists()


@transaction.atomic
def give(user):
    """Record that the person agreed to the current wording (once: asking again changes nothing)."""
    return LocationConsent.objects.get_or_create(user=user, text_version=TEXT_VERSION)[0]


def usable(user, reading):
    """The position as sent, only when the person agreed to location checks; otherwise it is dropped unread."""
    return reading if reading is not None and has(user) else None


@accounts.exporter("location_consent")
def export(user):
    """Part of "Download my data": when the person agreed to location checks and to which wording."""
    return [
        {"agreed_at": row.given_at.isoformat(), "wording_version": row.text_version}
        for row in LocationConsent.objects.filter(user=user)
    ]
