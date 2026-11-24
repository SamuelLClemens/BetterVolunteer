"""The owner's editor of who sees each part of the profile (PV1b): each section's audience chip as the owner reads it, the audiences the member may choose (never Public for a minor), the first-run suggested setup and "everything at once". Every write goes through sections.set_section, so apps.audience's check refuses an audience the member may not choose and lists that are not theirs."""

from dataclasses import dataclass

from django.db import transaction
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from apps.audience import lists
from apps.audience import services as audience
from apps.audience.models import AUDIENCES, CHOSEN, CONNECTIONS, ONLY_ME, PUBLIC

from . import sections
from .models import SECTIONS, ProfileSection

LABELS = dict(SECTIONS)
HEADER = (
    sections.NAME,
    sections.PHOTO,
    sections.BANNER,
    sections.LEVEL,
)  # chips drawn in the header
# The first-run suggestion (docs/MASTER-PLAN.md section 19): name, photo and level for Connections; every other part Only me.
SUGGESTED = {sections.NAME: CONNECTIONS, sections.PHOTO: CONNECTIONS, sections.LEVEL: CONNECTIONS}
ICONS = {ONLY_ME: "lock", CHOSEN: "people", CONNECTIONS: "handshake", PUBLIC: "globe"}
HELP = {
    ONLY_ME: gettext_lazy("Nobody else."),
    CHOSEN: gettext_lazy("Your connections on the lists you tick."),
    CONNECTIONS: gettext_lazy("Everyone you are connected with."),
    PUBLIC: gettext_lazy("Anyone with your link, signed in or not."),
}


@dataclass(frozen=True)
class Chip:
    """One part's audience as its owner reads it."""

    key: str
    label: str  # the part's name
    audience: str  # as the rule reads it: unknown is Only me, a minor's Public is Connections
    lists: frozenset  # ids of the lists chosen (Chosen connections only)
    list_names: tuple  # their names, in order

    @property
    def icon(self):
        return ICONS[self.audience]

    @property
    def audience_label(self):
        if self.audience != CHOSEN:
            return dict(AUDIENCES)[self.audience]
        if not self.list_names:
            return _("Chosen connections: no list, so only you")
        return _("Chosen: %(lists)s") % {"lists": ", ".join(self.list_names)}


def chips(profile, owned=None):
    """[Chip] for every part of the profile in page order, in at most four queries. Pass `owned` (lists.lists_of) when the page has it already."""
    owned = lists.lists_of(profile.user) if owned is None else owned
    names = {named.pk: named.name for named in owned}
    found = []
    for key, item in sections.items(profile).items():
        chosen = frozenset(pk for pk in item.lists if pk in names)
        found.append(
            Chip(
                key=key,
                label=LABELS[key],
                audience=audience.audience_of(item.audience, item.minor),
                lists=chosen,
                list_names=tuple(sorted((names[pk] for pk in chosen), key=str.lower)),
            )
        )
    return found


def choices(user):
    """(code, label, help) for each audience this member may choose, narrowest first."""
    return [(code, label, HELP[code]) for code, label in audience.choices_for(user)]


def needs_setup(profile):
    """True until the member has given any part an audience of their own: the first-run step shows until then."""
    return not ProfileSection.objects.filter(profile=profile).exists()


def _lists_for(chosen, list_ids):
    return list(list_ids or ()) if chosen == CHOSEN else []


def set_part(user, key, chosen, list_ids=()):
    """Give one part an audience (lists are read only for Chosen connections). ValueError for anything the member may not choose."""
    return sections.set_section(user, key, chosen, _lists_for(chosen, list_ids))


@transaction.atomic
def set_all(user, chosen, list_ids=()):
    """Give every part the same audience. ValueError, and nothing changes, for anything the member may not choose."""
    for key in sections.KEYS:
        set_part(user, key, chosen, list_ids)


@transaction.atomic
def set_up(user, choice):
    """The first-run step: "suggested" (name, photo and level for Connections, the rest Only me) or "keep" (every part keeps exactly the audience it reads as now, written as its own). ValueError for anything else."""
    from .services import profile_for  # noqa: PLC0415  (services reads sections, which this module reads)

    if choice == "suggested":
        for key in sections.KEYS:
            sections.set_section(user, key, SUGGESTED.get(key, ONLY_ME))
    elif choice == "keep":
        for chip in chips(profile_for(user)):
            sections.set_section(user, chip.key, chip.audience, sorted(chip.lists))
    else:
        raise ValueError(f"Unknown setup choice: {choice!r}")


def refusal(user, chosen, list_ids):
    """The words for a choice audience.check refused."""
    if chosen == CHOSEN and not list_ids:
        return _("Tick one or more of your lists for Chosen connections.")
    if chosen == PUBLIC and PUBLIC not in dict(audience.choices_for(user)):
        return _("Nothing of yours can be public while you are under 18.")
    return _("Choose who can see this part.")


def chip_for(user, key):
    """One part's chip as it reads now (the message after a save names it)."""
    from .services import profile_for  # noqa: PLC0415

    return next(chip for chip in chips(profile_for(user)) if chip.key == key)


def context_for(user, profile):
    """What the editor's templates read: every chip (in order, by key, and the header's), the choices, the member's lists and whether the first-run step still shows."""
    owned = lists.lists_of(user)
    found = chips(profile, owned)
    return {
        "chips": {chip.key: chip for chip in found},
        "chip_list": found,
        "header_chips": [chip for chip in found if chip.key in HEADER],
        "choices": choices(user),
        "my_lists": owned,
        "needs_setup": needs_setup(profile),
    }
