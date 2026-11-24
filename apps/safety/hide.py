"""Hide and show a profile or an image (E3a): the state is the newest line of the item, `set_hidden` adds a line and settles the item's open reports, and `for_owner` is what the owner is told. Hiding deletes nothing; staff do it in the admin."""

from collections import namedtuple

from django.db import transaction
from django.db.models import Max, Q
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from . import config
from .models import IMAGE, PROFILE, HideLine, Report, Resolution

# What the owner is told about, by the word `what()` gives: the profile page, or an image by the use it was stored for.
WHAT = {
    "profile": gettext_lazy("Your profile"),
    "photo": gettext_lazy("Your photo"),
    "banner": gettext_lazy("Your banner"),
    "image": gettext_lazy("Your picture"),
}
Told = namedtuple(
    "Told", "line what reason"
)  # a hidden item as its owner reads it: the line, "Your photo", the reason's words


class HideError(ValueError):
    """The change was refused; the message is safe to show to staff."""


def _kind(item):
    kind = item._meta.model_name
    if kind not in (PROFILE, IMAGE):
        raise TypeError("only a profile or an image can be hidden")
    return kind


def what(item):
    """The word the owner's notice uses: "profile", an image's use ("photo", "banner") or "image"."""
    if _kind(item) == PROFILE:
        return "profile"
    return item.kind if item.kind in WHAT else "image"


def owner_id(item):
    return item.user_id if _kind(item) == PROFILE else item.owner_id


def latest(item):
    """The newest hide line of this item, or None when staff never touched it."""
    return HideLine.objects.filter(**{_kind(item): item}).first()


def hidden_line(item):
    """The line that hid the item, or None while it is shown."""
    line = latest(item)
    return line if line is not None and line.to_hidden else None


def is_hidden(item):
    return hidden_line(item) is not None


@transaction.atomic
def set_hidden(item, hidden, reason, by, note=""):
    """Hide or show one item: add the line (from, to, reason, who and when), settle its open reports when hiding, and tell the owner when the state really changed. Returns the line."""
    allowed = config.settings().reasons if hidden else config.settings().restore_reasons
    if reason not in allowed:
        raise HideError(_("Choose a reason from the list."))
    kind = _kind(item)
    if type(item).objects.select_for_update().filter(pk=item.pk).first() is None:
        raise HideError(
            _("That item no longer exists.")
        )  # another request lines up behind this lock
    was = hidden_line(item) is not None
    line = HideLine.objects.create(
        kind=kind,
        from_hidden=was,
        to_hidden=hidden,
        reason=reason,
        note=config.clean_note(note),
        by=by,
        **{kind: item},
    )
    if hidden:
        settle(Report.objects.filter(**{kind: item}), Resolution.HIDDEN, by)
    if was != hidden:
        from . import notices  # a late import: the notice kinds pull in the hours rules

        notices.tell(line, owner_id(item), what(item))
    return line


def settle(reports, outcome, by):
    """Mark the open reports among `reports` settled: add-only, with who and when. Returns how many."""
    open_ones = list(reports.filter(resolution__isnull=True))
    Resolution.objects.bulk_create(
        [Resolution(report=r, outcome=outcome, by=by) for r in open_ones]
    )
    return len(open_ones)


def for_owner(user):
    """What this member is told is hidden: their profile and the images they still keep, each with the reason's words. Never who reported, never a staff note."""
    lines = HideLine.objects.filter(
        Q(profile__user=user) | Q(image__owner=user, image__removed__isnull=True)
    ).select_related("image")  # newest first
    seen, told = set(), []
    for line in lines:
        key = (line.kind, line.profile_id or line.image_id)
        if key in seen:
            continue
        seen.add(key)
        if line.to_hidden:
            word = "profile" if line.kind == PROFILE else what(line.image)
            told.append(Told(line, WHAT[word], config.label(line.reason)))
    return told


def hidden_profile_ids(ids):
    """Of these profile ids, the ones hidden now (their newest line says so), in one query: `is_hidden` for a list (PV1)."""
    newest = (
        HideLine.objects.filter(profile_id__in=ids)
        .values("profile")
        .annotate(newest=Max("id"))
        .values("newest")
    )
    rows = HideLine.objects.filter(pk__in=newest, to_hidden=True)
    return set(rows.values_list("profile_id", flat=True))


def newest_line_ids():
    """The id of each item's newest line (the state of every item staff ever touched), for the admin's lists."""
    ids = []
    for field in (PROFILE, IMAGE):
        rows = HideLine.objects.filter(**{f"{field}__isnull": False}).values(field)
        ids += rows.annotate(newest=Max("id")).values_list("newest", flat=True)
    return ids
