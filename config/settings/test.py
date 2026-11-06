"""Test settings: development settings plus fast password hashing, the test client host and throw-away folders for claim documents and images."""

import tempfile

from .dev import *  # noqa: F403
from .dev import STORAGES

ALLOWED_HOSTS = ["testserver", "localhost"]
LAUNCH_GATE_SECONDS = 0  # every test reads the gates afresh
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
STORAGES = {
    **STORAGES,
    "claim_documents": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
        "OPTIONS": {"location": tempfile.mkdtemp(prefix="bv-claims-")},
    },
    "images": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
        "OPTIONS": {"location": tempfile.mkdtemp(prefix="bv-images-")},
    },
}
