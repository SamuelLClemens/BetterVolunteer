"""The Wallet pass settings (D6): the switches and wording from data/wallet.json (DRAFT) and the issuer values from the environment only. Nothing secret is stored in a file, logged or shown; a file that cannot be read, or a missing value, means no pass is offered."""

import json
import logging
import os
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path

logger = logging.getLogger(__name__)
SOURCE = Path(__file__).resolve().parent.parent.parent / "data" / "wallet.json"
ENV_ISSUER = "BV_WALLET_ISSUER_ID"  # the Google Wallet issuer id (digits; not a secret, still kept in the environment)
ENV_EMAIL = "BV_WALLET_SA_EMAIL"  # the service account's email address
ENV_KEY = "BV_WALLET_SA_KEY"  # the service account's private key (PEM, \n allowed); a secret


@dataclass(frozen=True)
class Settings:
    google_enabled: bool = False
    apple_enabled: bool = False  # reserved: no Apple Wallet code exists
    class_suffix: str = "bv_member_card"
    program_name: str = "Better Volunteer member card"
    background_color: str = "#1b4965"
    origins: tuple = field(default_factory=tuple)


@cache
def settings():
    try:
        data = json.loads(SOURCE.read_text(encoding="utf-8"))
        origins = tuple(data["origins"])
        if not all(isinstance(o, str) and o.startswith("https://") for o in origins):
            raise ValueError("origins must be https addresses")
        return Settings(
            google_enabled=data["google_enabled"] is True,
            apple_enabled=data["apple_enabled"] is True,
            class_suffix=str(data["class_suffix"]),
            program_name=str(data["program_name"]),
            background_color=str(data["background_color"]),
            origins=origins,
        )
    except (OSError, ValueError, TypeError, KeyError):
        logger.warning("data/wallet.json cannot be read: no pass is offered", exc_info=True)
        return Settings()


def google_credentials():
    """(issuer id, service account email, PEM) from the environment, or None when any is missing. The PEM is never logged."""
    issuer = os.environ.get(ENV_ISSUER, "").strip()
    email = os.environ.get(ENV_EMAIL, "").strip()
    pem = os.environ.get(ENV_KEY, "").replace("\\n", "\n").strip()
    if not (issuer.isdigit() and "@" in email and pem):
        return None
    return issuer, email, pem
