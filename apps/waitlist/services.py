"""Waiting-list rules: join (the same for a new and an existing address), confirm, remove, purge, the counts, and the staff actions that invite and send."""

from datetime import timedelta

from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone

from apps.accounts.models import DOORS, Invitation, User

from . import config, invites, mail
from .models import Entry


def purge_cutoff():
    return timezone.now() - timedelta(days=config.settings().purge_unconfirmed_days)


def purge():
    """Delete entries nobody confirmed within the retention days. Confirmed entries are never purged."""
    return Entry.objects.filter(confirmed_at__isnull=True, created_at__lt=purge_cutoff()).delete()[
        0
    ]


def join(data):
    """Add an address and send its confirmation if the day's ceiling allows. An address already on the list changes nothing; the caller gives the same answer either way.

    An address that already has an account is added like any other (and marked joined), so the two cases cannot be told apart from outside.
    """
    purge()
    email = data["email"].strip().lower()
    now = timezone.now()
    with transaction.atomic():
        entry, created = Entry.objects.get_or_create(
            email=email,
            defaults={
                "door": data["door"],
                "country": data["country"],
                "language": data["language"],
                "city": data.get("city", ""),
                "org_name": data.get("org_name", ""),
                "category": data.get("category", ""),
                "org_number": data.get("org_number", ""),
                "consent_version": config.settings().consent_version,
                "consent_at": now,
            },
        )
        if created:
            user = User.objects.filter(email__iexact=email, waitlist_entry__isnull=True).first()
            if user is not None:
                entry.user, entry.joined_at = user, now
                entry.save(update_fields=["user", "joined_at"])
    if created:
        mail.send_confirmation(entry)
    return created


def find(token):
    """The entry a confirmation link belongs to (confirmed or not), or None. Looking changes nothing: mail scanners open links."""
    if not token:
        return None
    return Entry.objects.filter(
        token_hash=mail.hash_token(token), created_at__gte=purge_cutoff()
    ).first()


def confirm(token):
    """Mark the entry confirmed. One UPDATE decides, so two taps at once confirm once. False when the link is unknown or expired."""
    entry = find(token)
    if entry is None:
        return False
    Entry.objects.filter(pk=entry.pk, confirmed_at__isnull=True).update(confirmed_at=timezone.now())
    return True


def remove(email):
    """Delete the address at once, if it is there. The caller says the same thing whether or not it was."""
    Entry.objects.filter(email=email.strip().lower()).delete()


def joined(user):
    """An account was made for an address on the list: mark the row joined and tie it to the account."""
    Entry.objects.filter(email__iexact=user.email, user__isnull=True).update(
        user=user, joined_at=timezone.now()
    )


def public_counts():
    """Confirmed entries by door for the public page, or None until the list has `public_count_from` confirmed entries. Counts only; no person can be told from them."""
    confirmed = Entry.objects.filter(confirmed_at__isnull=False)
    total = confirmed.count()
    if total < config.settings().public_count_from:
        return None
    by_door = dict(confirmed.values_list("door").annotate(n=Count("pk")))
    return {"total": total, "doors": [(label, by_door.get(code, 0)) for code, label in DOORS]}


def counts():
    """The staff figures: every step of the list, in order."""
    rows = Entry.objects
    return {
        "all": rows.count(),
        "not_sent": rows.filter(confirm_sent_at__isnull=True, confirmed_at__isnull=True).count(),
        "waiting": rows.filter(confirm_sent_at__isnull=False, confirmed_at__isnull=True).count(),
        "confirmed": rows.filter(confirmed_at__isnull=False).count(),
        "invited": rows.filter(invited_at__isnull=False).count(),
        "joined": rows.filter(joined_at__isnull=False).count(),
        "joined_verified": joined_with_verified_hour(),
        "links_open": Invitation.objects.filter(token_hash__gt="", claimed_at__isnull=True)
        .filter(Q(expires_at__isnull=True) | Q(expires_at__gt=timezone.now()))
        .count(),
        "links_expired": Invitation.objects.filter(
            token_hash__gt="", claimed_at__isnull=True, expires_at__lte=timezone.now()
        ).count(),
    }


def invite(entries):
    """Invite the selected entries (L9): each confirmed address with no account and no working invitation gets an emailed one-click link, within the day's ceiling. Returns the numbers (see `invites.invite_all`)."""
    return invites.invite_all(list(entries))


def pending():
    """Entries whose confirmation waits for room in a day's ceiling, oldest first."""
    return Entry.objects.filter(
        confirmed_at__isnull=True, confirm_sent_at__isnull=True, created_at__gte=purge_cutoff()
    ).order_by("created_at")


def send_pending(entries=None):
    """Send confirmations while the day's ceiling has room. Returns (sent, still waiting, failed)."""
    entries = pending() if entries is None else entries
    sent = failed = 0
    waiting = list(entries.filter(pk__in=pending().values("pk")).order_by("created_at"))
    for position, entry in enumerate(waiting):
        result = mail.send_confirmation(entry)
        if result == mail.CEILING:
            return sent, len(waiting) - position, failed
        sent += result == mail.SENT
        failed += result == mail.FAILED
    return sent, 0, failed


def confirmed_count(door):
    """How many addresses of one door confirmed their email: the real size of that part of the list, for pages that may show it above a floor."""
    return Entry.objects.filter(confirmed_at__isnull=False, door=door).count()


def joined_with_verified_hour():
    """Joined members with at least one verified hour: the measure of L9, counted from the hours the team verified (never a self-report)."""
    from apps.hours.models import HourEntry

    return (
        Entry.objects.filter(joined_at__isnull=False, user__isnull=False)
        .filter(user__in=HourEntry.objects.filter(status="verified").values("user"))
        .count()
    )
