"""The switches and numbers of credentials, read once from data/credentials.json (DRAFT); a file that cannot be read means every part stays off."""

import json
import logging
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path

logger = logging.getLogger(__name__)
SOURCE = Path(__file__).resolve().parent.parent.parent / "data" / "credentials.json"
COUNTRIES = ("US", "IL")


@dataclass(frozen=True)
class Issuer:
    id: str  # the country's address: the issuer of its credentials
    keys: tuple = ()  # public keys (JWK) the other country trusts for it


@dataclass(frozen=True)
class Settings:
    issue_enabled: bool = (
        False  # issuing, the Passport page, checks of our own credentials (legal item 370)
    )
    recognition_enabled: bool = False  # the other country's credential counts here (item 371)
    verify_enabled: bool = False  # a person who is not a member may open an address (item 372)
    minors_enabled: bool = False  # a member under 18 may hold one (item 373)
    valid_days: int = 365
    visiting_needed: int = 1
    visiting_level: int = 3
    issuers: dict = field(default_factory=dict)


def _count(data, key):
    value = data[key]
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError(f"{key} must be a whole number of 1 or more")
    return value


def _issuer(entry):
    address = entry["id"]
    if not isinstance(address, str) or not address.startswith("https://"):
        raise ValueError("an issuer id must be an https address")
    return Issuer(address.rstrip("/"), tuple(dict(key) for key in entry["keys"]))


@cache
def settings():
    try:
        data = json.loads(SOURCE.read_text(encoding="utf-8"))
        return Settings(
            issue_enabled=data["issue_enabled"] is True,
            recognition_enabled=data["recognition_enabled"] is True,
            verify_enabled=data["verify_enabled"] is True,
            minors_enabled=data["minors_enabled"] is True,
            valid_days=_count(data, "valid_days"),
            visiting_needed=_count(data, "visiting_needed"),
            visiting_level=_count(data, "visiting_level"),
            issuers={code: _issuer(data["issuers"][code]) for code in COUNTRIES},
        )
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        logger.warning("data/credentials.json cannot be read: credentials stay off", exc_info=True)
        return Settings()
