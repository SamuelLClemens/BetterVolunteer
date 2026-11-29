"""Who sees which professional part (G11): each part has an audience of its own (a part with no row is Only me, never the profile's choice) and the one rule of apps.audience, can_see, decides every answer. A profile our team hid, a closed account and staff behave as everywhere else: the owner's alone, no back door. Recommendations are held by their own switch for everyone, the owner too."""

from apps.audience import services as audience
from apps.audience.models import CHOSEN, CONNECTIONS, ONLY_ME
from apps.profiles.editor import Chip
from apps.profiles.models import Profile
from apps.quests import minors
from apps.safety import hide

from . import config, parts
from .models import PartAudience


def withdrawn(user):
    """True for a closed account or a profile our team hid: the owner's alone."""
    if not user.is_active:
        return True
    profile = Profile.objects.filter(user=user).first()
    return profile is not None and hide.is_hidden(profile)


def _items(user):
    rows = {
        row.key: row for row in PartAudience.objects.filter(user=user).prefetch_related("lists")
    }
    gone, minor = withdrawn(user), minors.is_minor(user)
    found = {}
    for key in parts.KEYS:
        row = rows.get(key)
        if row is None:
            found[key] = audience.Item(user.pk, ONLY_ME, frozenset(), gone, minor)
        else:
            lists = frozenset(named.pk for named in row.lists.all())
            found[key] = audience.Item(user.pk, row.audience, lists, gone, minor)
    return found


def visible(viewer, user):
    """The keys of the professional parts this viewer may see: every available one for the owner, the ones whose audience reaches them for anyone else."""
    found = _items(user)
    wide = (CHOSEN, CONNECTIONS)
    needs = any(audience.audience_of(item.audience, item.minor) in wide for item in found.values())
    rel = audience.relation(viewer, user.pk) if needs else audience.NONE
    seen = {key for key, item in found.items() if audience.can_see(viewer, item, rel)}
    return frozenset(seen & set(parts.available()))


def page_for(viewer, user):
    """The parts a viewer reads on a member's professional page: the owner's own at once, anyone else only while the viewing switch is on."""
    if viewer is not None and viewer.is_authenticated and viewer.pk == user.pk:
        return visible(viewer, user)
    return visible(viewer, user) if config.view_enabled() else frozenset()


def set_part(user, key, chosen, lists=()):
    """Give one part an audience (lists only with Chosen connections, only the member's own; never Public for a minor); None takes it back to Only me. ValueError for an unknown part or an audience the member may not choose."""
    if key not in parts.KEYS:
        raise ValueError(f"Unknown part: {key!r}")
    if chosen is None:
        PartAudience.objects.filter(user=user, key=key).delete()
        return None
    value, list_ids = audience.check(user, chosen, lists if chosen == CHOSEN else ())
    row, _made = PartAudience.objects.update_or_create(
        user=user, key=key, defaults={"audience": value}
    )
    row.lists.set(list_ids)
    return row


def chips(user, owned):
    """[Chip] for every available part, as the owner reads it (the profile editor's Chip, so its form and styles apply). `owned` is lists.lists_of(user)."""
    names = {named.pk: named.name for named in owned}
    found = []
    for key, item in _items(user).items():
        if key not in parts.available():
            continue
        chosen = frozenset(pk for pk in item.lists if pk in names)
        found.append(
            Chip(
                key=key,
                label=parts.LABELS[key],
                audience=audience.audience_of(item.audience, item.minor),
                lists=chosen,
                list_names=tuple(sorted((names[pk] for pk in chosen), key=str.lower)),
            )
        )
    return found
