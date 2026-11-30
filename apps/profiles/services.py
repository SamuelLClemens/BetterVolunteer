"""Profile rules: who may open a profile and see each section (the one rule of apps.audience, through sections.py), the profile's own audience, the numbers on the page worked out from verified hours, and the badges they earn."""

import secrets
from dataclasses import dataclass, replace

from django.db import IntegrityError, transaction
from django.db.models import Count, Sum
from django.utils import timezone

from apps.accounts import services as accounts
from apps.audience import services as audience
from apps.events.models import EventCause
from apps.hours.models import HourEntry
from apps.levels import services as levels
from apps.social import invite

from . import badges, sections, thermometer
from . import value as time_value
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


def can_view(viewer, profile, found=None):
    """Whether this viewer may open the profile page: the owner always; anyone else while they may see at least one section (sections.visible), so a profile they may see nothing of answers like an unknown handle. A closed account or a page our team hid (E3a) is the owner's alone; staff have no back door."""
    return bool(sections.visible(viewer, profile, found))


def set_visibility(user, visibility):
    """The owner chooses who sees the profile, which every section without an audience of its own follows: only them, or anyone with the link (never for a minor: a minor's item is never Public). Anything else is refused (ValueError) and changes nothing."""
    if visibility not in dict(VISIBILITIES):
        raise ValueError(f"Unknown visibility: {visibility!r}")
    if visibility == PUBLIC and PUBLIC not in dict(audience.choices_for(user)):
        raise ValueError("A minor's profile is never public")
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
    """What the profile page shows of one person to one viewer: a part the viewer may not see is empty or None."""

    profile: Profile
    name: str  # "" when the person has not set a name or the viewer may not see it
    initials: str  # up to two letters for the round avatar; "" whenever the name is
    standing: levels.Standing | None  # the level, None when hidden
    thermometer: thermometer.Thermometer | None
    stats: Stats | None  # the Contributions tiles, None when hidden
    value: time_value.Estimate | None  # C10b: estimated value of the time, or None
    earned: list
    goal: tuple | None  # (badge, tier, value) the member is working towards, or None


def build(profile, shown=sections.ALL):
    """What the page shows of this profile to a viewer who may see the sections in `shown`, in at most five queries once the profile is loaded. A part outside `shown` is never computed, so no template can leak it."""
    user = profile.user
    name = user.display_name.strip() if sections.NAME in shown else ""
    counted = stats_for(user) if {sections.LEVEL, sections.STATS} & set(shown) else None
    standing = levels.standing_for(counted.minutes) if sections.LEVEL in shown else None
    earned, goal = [], None
    if sections.BADGES in shown:
        dates = _verified(user).values_list("worked_on", flat=True).distinct()
        values = badges.values_for(dates)
        values["people_invited"] = invite.people_joined(user)  # the Connector badge (C12)
        earned, goal = badges.earned(values), badges.next_goal(values)
    return ProfileView(
        profile=profile,
        name=name,
        initials="".join(word[0] for word in name.split()[:2]).upper(),
        standing=standing,
        thermometer=thermometer.build(standing) if standing else None,
        stats=counted if sections.STATS in shown else None,
        value=time_value.estimate(user, counted) if sections.STATS in shown else None,
        earned=earned,
        goal=goal,
    )


def mask(view, shown):
    """The same view with every part outside `shown` taken out (the link preview keeps only what a visitor may see)."""
    named, level, badged = sections.NAME in shown, sections.LEVEL in shown, sections.BADGES in shown
    return replace(
        view,
        name=view.name if named else "",
        initials=view.initials if named else "",
        standing=view.standing if level else None,
        thermometer=view.thermometer if level else None,
        stats=view.stats if sections.STATS in shown else None,
        value=view.value if sections.STATS in shown else None,
        earned=view.earned if badged else [],
        goal=view.goal if badged else None,
    )


@accounts.exporter("profile")
def export(user):
    """Part of "Download my data": the handle, who can see the profile and each section's own audience (with the names of the lists chosen), if a profile was ever opened."""
    profile = Profile.objects.filter(user=user).first()
    if profile is None:
        return None
    rows = profile.sections.prefetch_related("lists").order_by("key")
    return {
        "handle": profile.handle,
        "visibility": profile.visibility,
        "sections": {
            row.key: {"audience": row.audience, "lists": sorted(n.name for n in row.lists.all())}
            for row in rows
        },
        "public_since": profile.public_since.isoformat() if profile.public_since else None,
    }
