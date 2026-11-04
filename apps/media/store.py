"""The private image storage (E1): the only module that talks to `STORAGES["images"]`. Files sit under random keys; no URL for a file is ever asked for."""

import logging
import re
import secrets

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import storages

log = logging.getLogger(__name__)

KEY = re.compile(
    r"[0-9a-f]{32}"
)  # what a key looks like: 128 random bits in hex, nothing about the person


def enabled():
    """Images exist only where private storage is configured: `STORAGES["images"]` (a folder in dev and tests; production waits for a private bucket, docs/IMAGES-PROMPT.md)."""
    return "images" in settings.STORAGES


def _storage():
    return storages["images"]


def new_key():
    return secrets.token_hex(16)


def name(key):
    """Where a key lives in the bucket or folder: `images/<key>.jpg`."""
    return f"images/{key}.jpg"


def save(key, data):
    """Write the bytes under the key's name; never under another (a changed name would break the key)."""
    saved = _storage().save(name(key), ContentFile(data))
    if saved != name(key):
        delete(key)
        raise OSError("image storage changed the name")


def open_file(key):
    """A read handle on the stored bytes; `FileNotFoundError` when there are none."""
    return _storage().open(name(key), "rb")


def delete(key):
    """Delete the stored bytes. A failure is logged (the random key only) and reported as False, so the caller can try again later."""
    try:
        _storage().delete(name(key))
    except Exception:  # noqa: BLE001  (storage errors vary by backend; never block a member's action on one)
        log.exception("image file %s could not be deleted", key)
        return False
    return True
