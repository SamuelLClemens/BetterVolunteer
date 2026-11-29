"""The rules of the journal (JR1) that are decisions, not pages: which days a member may tie an entry to (their verified days), which opportunities refuse photos, who may see an entry and who may fetch its photos. Visibility is the one rule of `apps.audience` (`can_see`); this module only builds its input."""

from apps.audience import services as audience
from apps.audience.models import ONLY_ME
from apps.events.models import Event
from apps.hours.models import HourEntry
from apps.orgs.models import Organization
from apps.quests import minors

from . import access, config
from .models import NoPhotos, Photo


def verified_days(user):
    """The days (Event rows) this member has verified hours for, newest first."""
    ids = (
        HourEntry.objects.filter(user=user, status="verified", event__isnull=False)
        .values_list("event_id", flat=True)
        .distinct()
    )
    return (
        Event.objects.filter(pk__in=list(ids)).select_related("org").order_by("-starts_at", "-id")
    )


def verified_orgs(user):
    """The nonprofits this member has verified hours at."""
    ids = HourEntry.objects.filter(user=user, status="verified").values_list("org_id", flat=True)
    return Organization.objects.filter(pk__in=list(ids)).order_by("name")


def no_photos(event):
    """True when photos tied to this day are refused: our team marked it, or it serves a cause on the draft list (shelters, health care, children)."""
    if event is None:
        return False
    if NoPhotos.objects.filter(event=event).exists():
        return True
    return bool(set(event.cause_slugs) & set(config.no_photo_causes()))


def photos_may_leave_owner(owner):
    """Photos beyond Only me: never a minor member's (item 150 (b), until answered)."""
    return not minors.is_minor(owner)


def item_of(entry, owner=None):
    owner = owner or entry.user
    return audience.Item(
        entry.user_id,
        entry.audience,
        frozenset(entry.lists.values_list("pk", flat=True))
        if entry.audience == "chosen"
        else frozenset(),
        withdrawn=entry.hidden,
        minor=minors.is_minor(owner),
    )


def may_view(viewer, entry, rel=None):
    """True for the author always (a hidden entry comes with a notice); for anyone else only while sharing is on, the entry is not hidden, the viewer is of the author's class (adult or minor) and the audience rule lets them in."""
    if viewer is not None and viewer.is_authenticated and viewer.pk == entry.user_id:
        return access.may_journal(viewer)
    if not config.sharing_enabled() or entry.audience == ONLY_ME or entry.hidden:
        return False
    if viewer is None or not viewer.is_authenticated:
        return audience.can_see(viewer, item_of(entry))
    if not access.same_class(viewer, entry.user):
        return False
    return audience.can_see(viewer, item_of(entry), rel)


def may_fetch_photo(image, viewer):
    """The rule `apps.media` asks for a journal image that its owner is not fetching: the photo's entry is shared with this viewer, the member ticked that everyone shown agreed, the day does not refuse photos, and the photos switches are on. A hidden image never gets here (media checks that first)."""
    if not (config.photos_enabled() and config.sharing_enabled()):
        return False
    photo = Photo.objects.filter(image=image).select_related("entry__user", "entry__day").first()
    if photo is None:
        return False
    entry = photo.entry
    if not entry.photos_agreed or no_photos(entry.day) or not photos_may_leave_owner(entry.user):
        return False
    return may_view(viewer, entry)
