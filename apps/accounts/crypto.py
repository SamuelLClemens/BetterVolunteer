"""Encryption at rest for authenticator-app secrets and recovery-code seeds: Fernet, keyed from SECRET_KEY (and its fallbacks)."""

import base64
import hashlib

from cryptography.fernet import Fernet, MultiFernet
from django.conf import settings


def _box():
    keys = [settings.SECRET_KEY, *settings.SECRET_KEY_FALLBACKS]
    return MultiFernet(
        [
            Fernet(base64.urlsafe_b64encode(hashlib.sha256(f"bv-mfa:{key}".encode()).digest()))
            for key in keys
        ]
    )


def encrypt(text):
    return _box().encrypt(text.encode()).decode()


def decrypt(token):
    return _box().decrypt(token.encode()).decode()
