"""Profile rules: who may see a profile (the owner always; everyone else only while the owner has made it public), the numbers on the page worked out from verified hours, and the badges they earn."""

import secrets
from dataclasses import dataclass

from django.db import IntegrityError, transaction
from django.db.models import Count, Sum
from django.utils import timezone

from apps.accounts import services as accounts
from apps.events.models import EventCause
from apps.hours.models import HourEntry
from apps.levels import services as levels
from apps.safety import hide
from apps.social import invite

from . import badges, thermometer
from .models import PUBLIC, VISIBILITIES, Profile

HANDLE_ALPHABET = (
    "abcdefghijkmnpqrstuvwxyz23456789"  # no l, o, 0 or 1, so a link is easy to read out
)
HANDLE_LENGTH = 10


# --- The profile and who may see it ----------------------------------------------------------------


def _new_handle():
    return "".join(secrets.choice(HANDLE_ALPHABET) for _ in range(HANDLE_LENGTH))


def profile_for(user):
    """The person's profile, created on first use: private, with a random handle (never their name or email)."""
    profile = Profile.objects.select_related("photo", "banner").filter(user=user).first()
    for _attempt in range(5):
        if profile:
            return profile
        try:
            with transaction.atomic():
                return Profile.objects.create(user=user, handle=_new_handle())
        except IntegrityError:  # a handle clash, or a second request created the profile first
            profile = Profile.objects.select_related("photo", "banner").filter(user=user).first()
    raise RuntimeError("Could not create a profile handle")


def find(handle):
    """The profile with this handle, or None; whether anyone may see it is `can_view`."""
    return (
        Profile.objects.select_related("user", "photo", "banner")
        .filter(handle=handle.lower())
        .first()
    )


def can_view(viewer, profile):
    """The owner always; anyone else (a visitor included, staff too) only while the profile is public, the account active and the page not hidden by our team (E3a)."""
    if viewer is not None and viewer.is_authenticated and viewer.pk == profile.user_id:
        return True
    return profile.visibility == PUBLIC and profile.user.is_active and not hide.is_hidden(profile)


def set_visibility(user, visibility):
    """The owner chooses who sees the profile; anything but the listed choices is refused."""
    if visibility not in dict(VISIBILITIES):
        raise ValueError(f"Unknown visibility: {visibility!r}")
    profile = profile_for(user)
    if profile.visibility != visibility:
        profile.visibility = visibility
        profile.public_since = timezone.now() if visibility == PUBLIC else None
        profile.save(update_fields=["visibility", "public_since"])
    return profile


# --- The numbers on the page -----------------------------------------------------------------------


@dataclass(frozen=True)
class Stats:
    """Tiles built only from records that exist today; reviews, endorsements, invites and donations wait for their slices."""

    minutes: int  # verified
    days: int  # separate dates with a verified hour
    nonprofits: int
    causes: int  # of the volunteer days their hours were logged against; hours logged by hand carry no cause

    @property
    def hours(self):
        return self.minutes // 60

    @property
    def is_empty(self):
        return not self.minutes


def _verified(user):
    return HourEntry.objects.filter(user=user, status="verified")


def stats_for(user):
    """Verified hours, days, nonprofits and causes in three queries; pending, declined and withdrawn hours never count."""
    rows = _verified(user)
    total = rows.aggregate(minutes=Sum("minutes"), nonprofits=Count("org", distinct=True))
    days = rows.values("worked_on").distinct().count()
    causes = (
        EventCause.objects.filter(event__hour_entries__in=rows.values("pk"))
        .values("cause")
        .distinct()
        .count()
    )
    return Stats(total["minutes"] or 0, days, total["nonprofits"], causes)


# --- The whole page ---------------------------------------------------------------------------------


@dataclass(frozen=True)
class ProfileView:
    """What the profile page shows for one person."""

    profile: Profile
    name: str  # "" when the person has not set a name
    initials: str  # up to two letters for the round avatar
    standing: levels.Standing
    thermometer: thermometer.Thermometer
    stats: Stats
    earned: list
    goal: tuple | None  # (badge, tier, value) the member is working towards, or None


def build(profile):
    """Everything the page shows for this profile's owner, in five queries once the profile is loaded."""
    user = profile.user
    minutes_stats = stats_for(user)
    standing = levels.standing_for(minutes_stats.minutes)
    dates = _verified(user).values_list("worked_on", flat=True).distinct()
    values = badges.values_for(dates)
    values["people_invited"] = invite.people_joined(user)  # the Connector badge (C12)
    return ProfileView(
        profile=profile,
        name=user.display_name.strip(),
        initials="".join(word[0] for word in user.display_name.split()[:2]).upper(),
        standing=standing,
        thermometer=thermometer.build(standing),
        stats=minutes_stats,
        earned=badges.earned(values),
        goal=badges.next_goal(values),
    )


@accounts.exporter("profile")
def export(user):
    """Part of "Download my data": the handle and who can see the profile, if one was ever opened."""
    profile = Profile.objects.filter(user=user).first()
    if profile is None:
        return None
    return {
        "handle": profile.handle,
        "visibility": profile.visibility,
        "public_since": profile.public_since.isoformat() if profile.public_since else None,
    }
