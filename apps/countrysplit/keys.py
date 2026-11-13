"""The two secret keys of a split. Authenticator-app secrets and recovery-code seeds are encrypted with a key made from each site's DJANGO_SECRET_KEY (apps/accounts/crypto.py), and the Israeli site has its own, so a copied secret must be opened with the United States key and sealed with the Israeli one. The keys are read from environment variables named by the caller, never printed."""

import base64
import hashlib
import os
from dataclasses import dataclass

from cryptography.fernet import Fernet, InvalidToken
from django.core.management.base import CommandError

SOURCE_ENV, TARGET_ENV = "COUNTRYSPLIT_SOURCE_SECRET_KEY", "COUNTRYSPLIT_TARGET_SECRET_KEY"
# Where an authenticator keeps what is encrypted: type -> keys of its `data` (a list holds one encrypted text per item).
SEALED = {"totp": ("secret",), "recovery_codes": ("seed", "migrated_codes")}


def fernet(key):
    """The same derivation as apps.accounts.crypto._box (a test proves they agree)."""
    return Fernet(base64.urlsafe_b64encode(hashlib.sha256(f"bv-mfa:{key}".encode()).digest()))


def sealed_keys(kind):
    return SEALED.get(kind, ())


@dataclass
class Keys:
    source: Fernet | None = None
    target: Fernet | None = None

    @classmethod
    def read(cls, source_env=SOURCE_ENV, target_env=TARGET_ENV):
        s, t = os.environ.get(source_env, ""), os.environ.get(target_env, "")
        return cls(fernet(s) if s else None, fernet(t) if t else None)

    def need(self, source_env=SOURCE_ENV, target_env=TARGET_ENV):
        if not (self.source and self.target):
            raise CommandError(
                f"stored authenticator secrets must be re-sealed for the new site: set {source_env} and {target_env} "
                "(docs/OPS.md, Country split)"
            )

    def plain(self, side, kind, data):
        """`data` with its sealed parts opened, so two copies sealed under different keys can be compared."""
        box = self.source if side == "source" else self.target
        out = dict(data)
        for name in sealed_keys(kind):
            if name in out:
                out[name] = _map(out[name], lambda text: _open(box, text))
        return out

    def reseal(self, kind, data):
        out = dict(data)
        for name in sealed_keys(kind):
            if name in out:
                out[name] = _map(
                    out[name], lambda text: _seal(self.target, _open(self.source, text))
                )
        return out


def _map(value, fn):
    return [fn(v) for v in value] if isinstance(value, list) else fn(value)


def _open(box, text):
    try:
        return box.decrypt(text.encode()).decode()
    except InvalidToken as error:
        raise CommandError(
            "an authenticator secret did not open with the key given: check the key variable names"
        ) from error


def _seal(box, text):
    return box.encrypt(text.encode()).decode()
