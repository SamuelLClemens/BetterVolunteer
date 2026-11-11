"""Hooks into accounts: an account made for an address on the list marks its row joined, and "Download my data" includes the person's row. Deleting the account deletes the row (a cascade)."""

from django.db.models.signals import post_save
from django.dispatch import receiver

from apps.accounts import services as accounts
from apps.accounts.models import User

from . import invites, services


@receiver(post_save, sender=User, dispatch_uid="waitlist_mark_joined")
def mark_joined(sender, instance, created, **kwargs):
    if created:
        services.joined(instance)
        invites.claimed(instance.email)


@accounts.exporter("waiting_list")
def export(user):
    """Part of "Download my data": the waiting-list row tied to this account, or nothing."""
    entry = getattr(user, "waitlist_entry", None) if user.pk else None
    if entry is None:
        return None
    stamps = ("created_at", "confirm_sent_at", "confirmed_at", "invited_at", "joined_at")
    return {
        "email": entry.email,
        "door": entry.door,
        "country": entry.country,
        "language": entry.language,
        "city": entry.city,
        "organisation_name": entry.org_name,
        "category": entry.category,
        "register_number": entry.org_number,
        "consent_wording_version": entry.consent_version,
        "consent_at": entry.consent_at.isoformat(),
        **{
            name: getattr(entry, name).isoformat() if getattr(entry, name) else None
            for name in stamps
        },
    }
