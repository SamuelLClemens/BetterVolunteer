"""Account rules: who may join, where a person starts, and what they can take with them or delete."""

import time

from django.conf import settings
from django.contrib.auth import logout
from django.db.models import Q
from django.urls import NoReverseMatch, reverse
from django.utils import timezone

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


def nonprofit_door_open(door):
    """True when this door is the nonprofit one and `BV_NONPROFIT_OPEN` has opened it ahead of volunteers (L8a)."""
    return door == "nonprofit" and settings.NONPROFIT_OPEN


def may_join(email, door="member"):
    """Sign-up is open to invited addresses, to anyone at the nonprofit door once `BV_NONPROFIT_OPEN` is on, and to anyone once INVITE_ONLY is off."""
    email = email.strip().lower()
    if not settings.INVITE_ONLY or nonprofit_door_open(door):
        return True
    now = timezone.now()
    return (
        Invitation.objects.filter(email=email)
        .filter(
            Q(expires_at__isnull=True) | Q(expires_at__gt=now)
        )  # L9: an expired link stops working, its row stays
        .exists()
        or User.objects.filter(
            email__iexact=email
        ).exists()  # an existing account follows the normal flow
    )


INVITED_KEY = (
    "bv_invited_email"  # session: the address a waiting-list invitation link was sent to (L9)
)


def remember_invited(request, email):
    request.session[INVITED_KEY] = email.strip().lower()


def invited_email(request):
    """The address from an invitation link opened in this session, while its invitation still works; else None."""
    email = request.session.get(INVITED_KEY)
    if not email:
        return None
    if (
        Invitation.objects.filter(email=email)
        .filter(Q(expires_at__isnull=True) | Q(expires_at__gt=timezone.now()))
        .exists()
    ):
        return email
    request.session.pop(INVITED_KEY, None)
    return None


def start_url(user):
    """Where a signed-in person lands from `/`: the dashboard of their organization if they joined as one, else home."""
    from apps.orgs.services import landing_org  # organizations depend on accounts, so import late

    org = landing_org(user) if user is not None and user.is_authenticated else None
    if org is not None:
        return reverse("orgs:dashboard", kwargs={"org": org.slug})
    return reverse("home:index")


def after_join_url(user):
    """First page after joining: organizations start by registering theirs, members at Pick your first day (a day, or the promise to be told: L9)."""
    if user is not None and user.start != "member":
        try:
            return f"{reverse('orgs:new')}?kind={user.start}"
        except NoReverseMatch:  # no organization pages installed
            pass
    if user is not None and user.is_authenticated and user.start == "member":
        try:
            return reverse("home:first_day")
        except NoReverseMatch:  # no member home installed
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
            "city": user.city,
            "country": user.country,
            "date_of_birth": user.birth_date.isoformat() if user.birth_date else None,
            "confirmed_18_plus": user.adult_confirmed_at.isoformat()
            if user.adult_confirmed_at
            else None,
        },
        "passkeys": [
            {"name": key.wrap().name, "added": key.created_at.isoformat()}
            for key in user.authenticator_set.filter(type="webauthn")
        ],
        "authenticator_app": user.authenticator_set.filter(type="totp").exists(),
    }
    for name, func in _exporters.items():
        data[name] = func(user)
    return data


def signed_in_recently(request, seconds=None):
    """True when this session signed in within `seconds` (default RECENT_SIGN_IN_SECONDS); sessions without a record count as old."""
    return time.time() - request.session.get(SESSION_KEY, 0) < (
        seconds or settings.RECENT_SIGN_IN_SECONDS
    )


def delete_account(request):
    """Sign out and delete the signed-in person's account with everything that hangs off it."""
    user = request.user
    logout(request)
    user.delete()
