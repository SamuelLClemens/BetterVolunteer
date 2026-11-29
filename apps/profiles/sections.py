"""The sections of a profile and who sees each (PV1). A section follows its own audience where the member set one, else the profile's C10 choice (private is Only me, public is Public: today's choice migrates by being read, no stored row changes); the one rule of apps.audience, can_see, decides every answer. The page opens for a viewer who may see at least one section, so a handle shows nothing, not even that a person exists, to anyone who may see none."""

from collections import defaultdict

from django.db import transaction

from apps.audience import services as audience
from apps.audience.models import CHOSEN, CONNECTIONS, ONLY_ME
from apps.quests import minors
from apps.safety import hide

from . import look
from .models import SECTIONS, Profile, ProfileSection

KEYS = tuple(key for key, _label in SECTIONS)
ALL = frozenset(KEYS)
NAME, PHOTO, BANNER, LEVEL, STATS, BADGES, SKILLS, ENDORSEMENTS = KEYS


def _item(profile, row, withdrawn, minor, hidden=False):
    """One section as the rule reads it: its own audience and lists, or the profile's C10 choice; `hidden` when the owner hid its block from everyone else (PV1c, look.py)."""
    if row is None:
        return audience.Item(
            profile.user_id, profile.audience, frozenset(), withdrawn, minor, hidden
        )
    lists = frozenset(named.pk for named in row.lists.all())
    return audience.Item(profile.user_id, row.audience, lists, withdrawn, minor, hidden)


def items(profile):
    """{section key: audience.Item} for every section of this profile, in at most three queries. A profile our team hid, or a closed account, is withdrawn: its owner's alone."""
    rows = ProfileSection.objects.filter(profile=profile).prefetch_related("lists")
    own = {row.key: row for row in rows}
    withdrawn = not profile.user.is_active or hide.is_hidden(profile)
    minor, hidden = minors.is_minor(profile.user), look.hidden_sections(profile)
    return {key: _item(profile, own.get(key), withdrawn, minor, key in hidden) for key in KEYS}


def reach(found):
    """The widest audience among these sections (from items): who besides the owner may open the page (a hidden section reaches nobody)."""
    widths = (
        ONLY_ME if item.hidden else audience.audience_of(item.audience, item.minor)
        for item in found.values()
    )
    return max(widths, key=audience.WIDTH.__getitem__)


def _needs_relation(found):
    wide = (CHOSEN, CONNECTIONS)
    return any(audience.audience_of(item.audience, item.minor) in wide for item in found.values())


def visible(viewer, profile, found=None):
    """The keys of the sections this viewer may see: every one for the owner, none for someone who may not open the page. Pass `found` (from items) to answer for several viewers of one profile."""
    found = items(profile) if found is None else found
    rel = audience.relation(viewer, profile.user_id) if _needs_relation(found) else audience.NONE
    return frozenset(key for key, item in found.items() if audience.can_see(viewer, item, rel))


def many(viewer, user_ids):
    """{user id: (handle, visible section keys)} for these members' profiles, in a fixed number of queries whatever their number (lists of people use this). A member without a profile, with a closed account, or of whom the viewer may see nothing is left out."""
    profiles = list(
        Profile.objects.select_related("user").filter(
            user_id__in=list(user_ids), user__is_active=True
        )
    )
    if not profiles:
        return {}
    own = defaultdict(dict)
    for row in ProfileSection.objects.filter(profile__in=profiles).prefetch_related("lists"):
        own[row.profile_id][row.key] = row
    hidden = hide.hidden_profile_ids([profile.pk for profile in profiles])
    rels = audience.relations(viewer, [profile.user_id for profile in profiles])
    found = {}
    for profile in profiles:
        rel, minor = rels.get(profile.user_id, audience.NONE), minors.is_minor(profile.user)
        withdrawn, rows, off = profile.pk in hidden, own[profile.pk], look.hidden_sections(profile)
        keys = frozenset(
            key
            for key in KEYS
            if audience.can_see(
                viewer, _item(profile, rows.get(key), withdrawn, minor, key in off), rel
            )
        )
        if keys:
            found[profile.user_id] = (profile.handle, keys)
    return found


@transaction.atomic
def set_section(user, key, chosen_audience, lists=()):
    """Give one section of the member's profile an audience of its own (with lists of their own for Chosen connections); None takes it back to the profile's audience. ValueError: an unknown section, or an audience they may not choose (Public for a minor)."""
    from .services import profile_for  # noqa: PLC0415  (services reads this module)

    if key not in KEYS:
        raise ValueError(f"Unknown section: {key!r}")
    profile = profile_for(user)
    if chosen_audience is None:
        ProfileSection.objects.filter(profile=profile, key=key).delete()
        return None
    value, list_ids = audience.check(user, chosen_audience, lists)
    row, _created = ProfileSection.objects.update_or_create(
        profile=profile, key=key, defaults={"audience": value}
    )
    row.lists.set(list_ids)
    return row
