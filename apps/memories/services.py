"""Writing the journal (JR1): create, edit and delete an entry, add and remove photos, and choose who sees an entry. Every rule that is a decision lives here, not in the pages: a new entry is Only me; a day or nonprofit must be one the member has verified hours for; an opportunity that refuses photos refuses them on both paths (adding a photo, and tying an entry that has photos to such a day); before a photo goes beyond Only me the member ticks "Everyone shown agreed"; deleting removes the stored files. Raises `JournalError` (the message is safe to show)."""

from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from apps.audience import services as audience
from apps.audience.models import ONLY_ME
from apps.media import services as media
from apps.media.encode import ImageError
from apps.safety import restrictions

from . import access, config, rules
from .models import Entry


class JournalError(ValueError):
    """The change was refused; the message is safe to show to the member."""


def _clean_body(text):
    body = (text or "").strip()
    if not body:
        raise JournalError(_("Write something first."))
    if len(body) > config.entry_max_chars():
        raise JournalError(_("This entry is too long. Shorten it and try again."))
    return body


def _number(value):
    try:
        return int(value) if value not in (None, "") else None
    except (TypeError, ValueError):
        raise JournalError(_("Choose one of your days with verified hours.")) from None


def _tie(user, day_id, org_id):
    """The day and nonprofit an entry is tied to: each empty, or one the member has verified hours for. A day brings its nonprofit."""
    day = org = None
    day_id, org_id = _number(day_id), _number(org_id)
    if day_id:
        day = rules.verified_days(user).filter(pk=day_id).first()
        if day is None:
            raise JournalError(_("Choose one of your days with verified hours."))
        org = day.org
    elif org_id:
        org = rules.verified_orgs(user).filter(pk=org_id).first()
        if org is None:
            raise JournalError(_("Choose a nonprofit you have verified hours at."))
    return day, org


@transaction.atomic
def create(user, body, day_id=None, org_id=None):
    """A new entry, Only me."""
    if not access.may_journal(user):
        raise JournalError(_("The journal is not available."))
    if restrictions.is_limited(user):
        raise JournalError(restrictions.refusal())
    text = _clean_body(body)
    today = timezone.now().date()
    if Entry.objects.filter(user=user, created_at__date=today).count() >= config.entries_per_day():
        raise JournalError(_("You wrote a lot today. Try again tomorrow."))
    day, org = _tie(user, day_id, org_id)
    return Entry.objects.create(user=user, body=text, day=day, org=org, audience=ONLY_ME)


@transaction.atomic
def update(entry, body, day_id=None, org_id=None):
    """Change the words and what the entry is tied to. An entry that has photos cannot be tied to a day that refuses photos."""
    if not access.may_journal(entry.user):
        raise JournalError(_("The journal is not available."))
    text = _clean_body(body)
    day, org = _tie(entry.user, day_id, org_id)
    if rules.no_photos(day) and entry.photos.exists():
        raise JournalError(
            _(
                "This day takes no photos. Remove the photos from the entry before tying it to this day."
            )
        )
    entry.body, entry.day, entry.org = text, day, org
    entry.save(update_fields=["body", "day", "org", "updated_at"])
    return entry


def delete(entry):
    """Delete the entry and take every one of its photos out of use (the files are deleted when the change is saved)."""
    with transaction.atomic():
        for photo in entry.photos.select_related("image"):
            if photo.image:
                media.remove(photo.image)
        entry.delete()


def add_photo(entry, upload, agreed=False):
    """Add one photo (re-encoded without location data). On an entry that is shared the tick "Everyone shown agreed" must be in place, now or from before."""
    if not access.may_photos(entry.user):
        raise JournalError(_("Photos are not available."))
    if rules.no_photos(entry.day):
        raise JournalError(_("This day takes no photos."))
    if entry.photos.count() >= config.photos_per_entry():
        raise JournalError(_("This entry holds the most photos we allow."))
    shared = entry.audience != ONLY_ME
    if shared and not (agreed or entry.photos_agreed):
        raise JournalError(
            _("Tick that everyone shown agreed before adding a photo to a shared entry.")
        )
    if shared and not rules.photos_may_leave_owner(entry.user):
        raise JournalError(_("Photos stay Only me for now."))
    try:
        image = media.accept(entry.user, upload, media.JOURNAL)
    except ImageError as error:
        raise JournalError(str(error)) from error
    try:
        with transaction.atomic():
            entry.photos.create(image=image, position=entry.photos.count())
            if shared and agreed and not entry.photos_agreed:
                entry.photos_agreed = True
                entry.save(update_fields=["photos_agreed"])
    except Exception:
        media.remove(image)
        raise
    return image


def remove_photo(entry, photo_id):
    """Take one photo of the entry out of use."""
    photo = entry.photos.select_related("image").filter(pk=_number(photo_id)).first()
    if photo is None:
        raise JournalError(_("That photo is not in this entry."))
    with transaction.atomic():
        if photo.image:
            media.remove(photo.image)
        photo.delete()


@transaction.atomic
def share(entry, chosen, list_ids=(), agreed=False):
    """Choose who sees the entry. Only me is always allowed; a wider audience needs the sharing switch and a choice PV1 allows. When the entry has photos, the member's tick "Everyone shown agreed" is needed, the day must take photos and a minor's photos stay Only me. Going back to Only me clears the tick."""
    owner = entry.user
    if not access.may_journal(owner):
        raise JournalError(_("The journal is not available."))
    if chosen != ONLY_ME and not access.may_share(owner):
        raise JournalError(_("Sharing is not available."))
    try:
        stored, lists = audience.check(owner, chosen, list_ids)
    except ValueError:
        raise JournalError(_("Choose who sees this entry.")) from None
    if stored != ONLY_ME and entry.photos.exists():
        if rules.no_photos(entry.day):
            raise JournalError(_("This day takes no photos. Remove the photos to share the words."))
        if not rules.photos_may_leave_owner(owner):
            raise JournalError(_("Photos stay Only me for now. Remove them to share the words."))
        if not (agreed or entry.photos_agreed):
            raise JournalError(_("Tick that everyone shown agreed before sharing photos."))
    entry.audience = stored
    entry.photos_agreed = bool(stored != ONLY_ME and (agreed or entry.photos_agreed))
    entry.save(update_fields=["audience", "photos_agreed", "updated_at"])
    entry.lists.set(lists)
    return entry
