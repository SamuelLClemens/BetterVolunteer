"""Emailed sign-in links: issue one for an existing account, look one up, and spend it exactly once."""

import hashlib
import secrets
from datetime import timedelta

from allauth.account.utils import filter_users_by_email
from allauth.utils import build_absolute_uri
from django.db import transaction
from django.urls import reverse
from django.utils import timezone
from django.utils.http import urlencode

from .models import SignInLink

LIFETIME = timedelta(minutes=15)
MAX_OPEN = 5  # someone asking again and again keeps only their newest few links alive
KEEP_SPENT = timedelta(days=1)  # spent and expired rows are removed a day later


def _hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def user_for(email):
    """The active account that owns this address, or None (the caller must not reveal which)."""
    users = filter_users_by_email(email.strip(), is_active=True, prefer_verified=True)
    return users[0] if users else None


def issue(user, email):
    """Create a link for `user` (sent to `email`) and return its secret token; only the hash is stored."""
    now = timezone.now()
    SignInLink.objects.filter(expires_at__lt=now - KEEP_SPENT).delete()
    open_links = SignInLink.objects.filter(user=user, used_at__isnull=True, expires_at__gt=now)
    oldest = open_links.order_by("-created_at").values_list("pk", flat=True)[MAX_OPEN - 1 :]
    SignInLink.objects.filter(pk__in=list(oldest)).delete()
    token = secrets.token_urlsafe(32)
    SignInLink.objects.create(
        user=user, email=email.strip().lower(), token_hash=_hash(token), expires_at=now + LIFETIME
    )
    return token


def _open(token):
    return SignInLink.objects.filter(
        token_hash=_hash(token),
        used_at__isnull=True,
        expires_at__gt=timezone.now(),
        user__is_active=True,
    )


def lookup(token):
    """The unspent, unexpired link for this token, or None. Looking never spends it: mail scanners open links."""
    return _open(token).select_related("user").first()


def spend(token):
    """Mark the link used and return it, or None when it is unknown, used or expired.

    One UPDATE decides the winner, so two clicks at once sign in once. Spending a link also closes
    the person's other open links.
    """
    now = timezone.now()
    with transaction.atomic():
        if not _open(token).update(used_at=now):
            return None
        link = SignInLink.objects.select_related("user").get(token_hash=_hash(token))
        SignInLink.objects.filter(user=link.user, used_at__isnull=True).update(used_at=now)
    return link


def url(request, token, next_url=None):
    """The absolute address to put in the email; `next_url` (already checked) returns the person to their page."""
    path = reverse("account_sign_in_link", kwargs={"token": token})
    return build_absolute_uri(
        request, f"{path}?{urlencode({'next': next_url})}" if next_url else path
    )
