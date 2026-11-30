"""How a member lays out their profile page (PV1c): the blocks of the page in their order with any hidden from everyone else, one accent colour from a contrast-tested set, a guide pose as the avatar and one pinned highlight. A block registers itself (another slice calls `register` from its AppConfig.ready), so this module names no other slice's part; a hidden block's section is hidden in the one rule, apps.audience.services.can_see, so every page, list and search that reads sections leaves it out."""

from dataclasses import dataclass

from django.utils.translation import gettext_lazy as _

from apps.accounts import services as accounts
from apps.mascot import kit

from . import avatar
from .models import Profile

# The accent set (static/profiles/accents.css holds the colours; apps/profiles/tests/test_accents.py measures each in both themes). "" keeps the page's track colour.
ACCENTS = {
    "leaf": _("Green"),
    "plum": _("Purple"),
    "brick": _("Red"),
    "teal": _("Teal"),
    "gold": _("Gold"),
}


@dataclass(frozen=True)
class Block:
    """One part of the page body: `template` draws it (it reads the page's context), `section` is the profile section that decides who sees it (None for a block only the owner sees, which cannot be hidden because nobody else sees it)."""

    key: str
    label: str
    template: str
    section: str | None
    position: int  # its place on a page whose owner has not moved it

    @property
    def owner_only(self):
        return self.section is None


@dataclass(frozen=True)
class Pin:
    """A kind of highlight a member may pin above the body: `options(view)` lists (ref, label) they may choose from what the page built, `resolve(view, ref)` returns the thing to draw or None, `section` is the profile section it belongs to, and `template` draws it as `pinned`."""

    kind: str
    label: str
    section: str
    template: str
    options: object
    resolve: object


_blocks = {}
PINS = {}


def register(key, label, template, section=None, position=100):
    """Add a block to every profile page (another slice calls this from its AppConfig.ready). The same key twice keeps the last."""
    _blocks[key] = Block(key, label, template, section, position)


def register_pin(kind, label, section, template, options, resolve):
    """Add a kind of pinned highlight (a memory, a recommendation): the member chooses one of `options(view)`."""
    PINS[kind] = Pin(kind, label, section, template, options, resolve)


def default_order():
    return [block.key for block in sorted(_blocks.values(), key=lambda b: (b.position, b.key))]


def ordered(profile):
    """Every registered block in the member's order: the keys they placed first (a key no longer registered is skipped), then any block added since, in its own place."""
    known = default_order()
    placed = [key for key in profile.block_order if key in _blocks]
    return [_blocks[key] for key in placed + [key for key in known if key not in placed]]


def hidden_keys(profile):
    """The registered blocks this member hid from everyone else (a block only they see is never counted)."""
    return frozenset(
        key for key in profile.hidden_blocks if key in _blocks and not _blocks[key].owner_only
    )


def hidden_sections(profile):
    """The profile sections of the hidden blocks: apps/profiles/sections.py passes these to the rule."""
    return frozenset(_blocks[key].section for key in hidden_keys(profile))


def page_blocks(profile, shown, is_owner):
    """The blocks to draw, in order: the owner's own page draws each one (a hidden one marked), another viewer's only those of a section in `shown` (a hidden section is never in it)."""
    hidden = hidden_keys(profile)
    return [
        (block, block.key in hidden)
        for block in ordered(profile)
        if (is_owner if block.owner_only else block.section in shown)
    ]


def accent_of(profile):
    return profile.accent if profile.accent in ACCENTS else ""


def avatar_of(profile, shown):
    """The pose to draw in place of the photo, while the viewer may see the photo section and the guide kit is on and holds it; else ""."""
    from .sections import PHOTO  # noqa: PLC0415  (sections reads this module)

    if PHOTO not in shown or not profile.avatar_pose:
        return ""
    return profile.avatar_pose if kit.pose(profile.avatar_pose) else ""


def pinned(profile, view, shown):
    """(pin, thing) for the member's highlight when the viewer may see its section, else None: a highlight follows its section, so nothing shows (not even an empty slot) to someone who may not see it."""
    pin = PINS.get(profile.pin_kind)
    if pin is None or pin.section not in shown:
        return None
    thing = pin.resolve(view, profile.pin_ref)
    return (pin, thing) if thing is not None else None


def _save(user, **fields):
    from .services import profile_for  # noqa: PLC0415  (services reads sections, which reads this module)

    profile = profile_for(user)
    for name, value in fields.items():
        setattr(profile, name, value)
    profile.save(update_fields=list(fields))
    return profile


def move(user, key, step):
    """Move a block one place up (step -1) or down (+1). ValueError: an unknown block."""
    if key not in _blocks or step not in (-1, 1):
        raise ValueError(f"Unknown block: {key!r}")
    from .services import profile_for  # noqa: PLC0415

    keys = [block.key for block in ordered(profile_for(user))]
    at = keys.index(key)
    to = min(max(at + step, 0), len(keys) - 1)
    keys.insert(to, keys.pop(at))
    return _save(user, block_order=keys)


def set_hidden(user, key, hide):
    """Hide a block from everyone else, or show it again with the audience it had. ValueError: an unknown block or one only the owner sees."""
    if key not in _blocks or _blocks[key].owner_only:
        raise ValueError(f"Unknown block: {key!r}")
    from .services import profile_for  # noqa: PLC0415

    keys = [k for k in profile_for(user).hidden_blocks if k in _blocks and k != key]
    return _save(user, hidden_blocks=keys + [key] if hide else keys)


def set_accent(user, key):
    if key and key not in ACCENTS:
        raise ValueError(f"Unknown accent: {key!r}")
    return _save(user, accent=key)


def set_avatar(user, pose):
    """A pose of the guide kit, or "" for the photo or initials. ValueError: a pose the kit does not hold."""
    if pose and pose not in kit.keys():
        raise ValueError(f"Unknown pose: {pose!r}")
    return _save(user, avatar_pose=pose)


def built_of(profile, shown):
    """The built avatar (AV1) as SVG to draw where the photo goes, while the viewer may see the photo section and five valid choices are stored; else ""."""
    from .sections import PHOTO  # noqa: PLC0415  (sections reads this module)

    return avatar.render(profile.avatar) if PHOTO in shown else ""


def built_for(user):
    """The member's own built avatar as SVG, for their home page: one read, and no profile is made just to look (a member with none has none)."""
    return avatar.render(Profile.objects.filter(user=user).values_list("avatar", flat=True).first())


def set_built(user, raw):
    """Store the five choices of the avatar builder (`raw`: a mapping such as request.POST). ValueError: any choice not in the manifest, and nothing is stored."""
    picked = avatar.clean(raw)
    if picked is None:
        raise ValueError("Unknown avatar part")
    return _save(user, avatar=picked)


def set_pin(user, kind, ref, view):
    """Pin one highlight the member may choose today (from `view`, their own page's build), or clear it with kind "". ValueError: a kind or ref not on offer."""
    if not kind:
        return _save(user, pin_kind="", pin_ref="")
    pin = PINS.get(kind)
    if pin is None or ref not in {key for key, _label in pin.options(view)}:
        raise ValueError(f"Unknown highlight: {kind!r} {ref!r}")
    return _save(user, pin_kind=kind, pin_ref=ref)


@accounts.exporter("profile_look")
def export(user):
    """The layout choices, for Download my data."""
    profile = Profile.objects.filter(user=user).first()
    if profile is None:
        return None
    return {
        "accent": profile.accent,
        "avatar_pose": profile.avatar_pose,
        "avatar": profile.avatar,
        "block_order": profile.block_order,
        "hidden_blocks": profile.hidden_blocks,
        "pinned": {"kind": profile.pin_kind, "ref": profile.pin_ref} if profile.pin_kind else None,
    }


# The blocks of the page as built today (PV1, IM1). JR1, G11 and later slices register their own.
register("stats", _("Contributions"), "profiles/_tiles.html", "stats", 10)
register("badges", _("Badges"), "profiles/_badges.html", "badges", 20)
register("impact", _("Your impact"), "profiles/_block_impact.html", None, 30)
register("skills", _("Skills"), "profiles/_block_skills.html", "skills", 40)
register("endorsements", _("Endorsements"), "profiles/_block_endorsements.html", "endorsements", 50)


def _badge_options(view):
    return [(item.badge.slug, item.badge.label) for item in view.earned]


def _badge(view, ref):
    return next((item for item in view.earned if item.badge.slug == ref), None)


register_pin("badge", _("A badge"), "badges", "profiles/_pin_badge.html", _badge_options, _badge)
