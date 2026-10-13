"""Account rules: who may join, where a person starts, and what they can take with them or delete."""

import time

from django.conf import settings
from django.contrib.auth import logout
from django.urls import NoReverseMatch, reverse

from .models import Invitation, User
from .signals import SESSION_KEY

# Apps that hold a person's data register an exporter, so "Download my data" stays complete.
_exporters = {}


def exporter(name):
    """Decorator: register `func(user) -> JSON-ready data` under `name` in the data export."""

    def register(func):
        _exporters[name] = func
        return func

    return register


def may_join(email):
    """Sign-up is open to invited addresses (and to anyone once INVITE_ONLY is off)."""
    email = email.strip().lower()
    if not settings.INVITE_ONLY:
        return True
    return (
        Invitation.objects.filter(email=email).exists()
        or User.objects.filter(
            email__iexact=email
        ).exists()  # an existing account follows the normal flow
    )


def start_url(user):
    """Where a signed-in person lands from `/`; slice C2 sends organisation owners to their dashboard."""
    return reverse("home:index")


def after_join_url(user):
    """First page after joining: organisations start by registering theirs (C2), members at home."""
    if user is not None and user.start != "member":
        try:
            return f"{reverse('orgs:new')}?kind={user.start}"
        except NoReverseMatch:  # organisations arrive in slice C2
            pass
    return start_url(user)


def export_data(user):
    """Everything we hold about this person, as JSON-ready data."""
    data = {
        "account": {
            "email": user.email,
            "display_name": user.display_name,
            "joined": user.date_joined.isoformat(),
            "started_as": user.start,
            "confirmed_18_plus": user.adult_confirmed_at.isoformat()
            if user.adult_confirmed_at
            else None,
        },
        "passkeys": [
            {"name": key.wrap().name, "added": key.created_at.isoformat()}
            for key in user.authenticator_set.filter(type="webauthn")
        ],
    }
    for name, func in _exporters.items():
        data[name] = func(user)
    return data


def signed_in_recently(request):
    """True when this session signed in within RECENT_SIGN_IN_SECONDS; sessions without a record count as old."""
    return time.time() - request.session.get(SESSION_KEY, 0) < settings.RECENT_SIGN_IN_SECONDS


def delete_account(request):
    """Sign out and delete the signed-in person's account with everything that hangs off it."""
    user = request.user
    logout(request)
    user.delete()
