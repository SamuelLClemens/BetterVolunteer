"""Rules for stored images (E1): accept an upload, remove an image, open its file and find the image a viewer may fetch. E1b calls these; nothing else touches the store."""

import re
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from . import encode, store, visibility
from .encode import ImageError
from .limits import limits
from .models import Image

KIND = re.compile(r"[a-z][a-z_]{1,23}")
JOURNAL = "journal"  # the kind of a photo in a member's journal (JR1): its own cap, `journal_live_per_owner`


class Unavailable(ImageError):
    """Images are off here: the private storage is not configured."""


enabled = store.enabled


def accept(owner, upload, kind, crop=None):
    """Keep one image for `owner`: read at most 10 MB, check the type by its bytes, re-encode to a JPEG of at most 2048 px (cut to a ratio first when a `crop.Crop` is given), store it under a random key and return the row. Raises `ImageError`.

    Call it outside a transaction that might roll back: the file is written before the row is saved.
    """
    if not enabled():
        raise Unavailable(_("Photos are not available yet."))
    if not KIND.fullmatch(kind):
        raise ValueError("an image kind is a short lower-case word")
    data = encode.reencode(encode.read(upload), crop)  # the slow part runs before any lock is taken
    with transaction.atomic():
        get_user_model().objects.select_for_update().get(
            pk=owner.pk
        )  # one member's uploads in turn
        _check_limits(owner, kind)
        key = store.new_key()
        store.save(key, data)
        try:
            return Image.objects.create(owner=owner, kind=kind, key=key, size=len(data))
        except Exception:
            store.delete(key)
            raise


def accept_import(data, kind, side=1024):
    """Keep a picture copied from a nonprofit's own website (R3): the same checks and re-encode as an upload (type from the bytes, pixel limit, EXIF and every other tag dropped), cut down to `side` pixels, owned by nobody. Raises `ImageError`."""
    if not enabled():
        raise Unavailable(_("Photos are not available yet."))
    if not KIND.fullmatch(kind):
        raise ValueError("an image kind is a short lower-case word")
    out = encode.reencode(data, None, side)
    key = store.new_key()
    store.save(key, out)
    try:
        return Image.objects.create(owner=None, kind=kind, key=key, size=len(out))
    except Exception:
        store.delete(key)
        raise


def _check_limits(owner, kind):
    """The member's caps (data/media.json): images kept at once (journal photos are counted apart, JR1), and images sent in 24 hours."""
    mine = Image.objects.filter(owner=owner)
    live = mine.filter(removed__isnull=True)
    if kind == JOURNAL:
        full = live.filter(kind=JOURNAL).count() >= limits().journal_live_per_owner
    else:
        full = live.exclude(kind=JOURNAL).count() >= limits().live_per_owner
    if full:
        raise ImageError(_("You keep the most images we allow. Remove one to add another."))
    if (
        mine.filter(created__gte=timezone.now() - timedelta(days=1)).count()
        >= limits().uploads_per_day
    ):
        raise ImageError(_("You have sent a lot of images today. Try again tomorrow."))


def remove(image):
    """Take an image out of use at once; its file is deleted when the change is saved and the row stays as the record (the key is cleared once the file is gone). Safe to repeat."""
    with transaction.atomic():
        row = Image.objects.select_for_update().get(pk=image.pk)
        if row.removed is None:
            row.removed = timezone.now()
            row.save(update_fields=["removed"])
            if row.key:
                transaction.on_commit(lambda: _finish(row.pk, row.key))
    image.removed = row.removed


def _finish(pk, key):
    """Delete the file of a removed image; once it is gone the row forgets the key (kept when the delete failed, so a later run can try again)."""
    if store.delete(key):
        Image.objects.filter(pk=pk).update(key="")


def finish_removals():
    """Retry every removed image whose file could not be deleted earlier (for a scheduled job); returns how many are done."""
    waiting = list(
        Image.objects.filter(removed__isnull=False).exclude(key="").values_list("pk", "key")
    )
    for pk, key in waiting:
        _finish(pk, key)
    return len(waiting)


def open(image):  # noqa: A001  (the name E1b calls; nothing in this module needs the built-in)
    """A read handle on an image that is still in use (the caller closes it). `FileNotFoundError` when it was removed or its file is gone."""
    if image.removed is not None or not image.key:
        raise FileNotFoundError("this image was removed")
    return store.open_file(image.key)


def find(key, viewer):
    """The image `viewer` may fetch, or None. The answer is the same whether the key is unknown, the image removed, the viewer not allowed or the storage off."""
    if not enabled() or not isinstance(key, str) or not store.KEY.fullmatch(key):
        return None
    image = Image.objects.filter(key=key, removed__isnull=True).first()
    if image is None or not visibility.allowed(image, viewer):
        return None
    return image
