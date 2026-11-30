"""The switches of identity checks (slice ID1): the provider is on only while BV_IDENTITY_PROVIDER names it and its three secrets are set; the in-person route and each moment come from data/identity.json (DRAFT; legal items 510 to 518). A file that cannot be read keeps everything off."""

import json
import os
from functools import cache
from pathlib import Path

SOURCE = Path(__file__).resolve().parent.parent.parent / "data" / "identity.json"
PROVIDER = "didit"
MOMENTS = ("cash_benefit", "public_photo", "team_role", "after_report")
DEFAULTS = {
    "in_person_enabled": False,
    "moments": {},
    "provider_host": "https://verification.didit.me",
    "webhook_tolerance_seconds": 300,
    "request_timeout_seconds": 10,
    "document_types": ["identity_card", "passport", "driving_licence", "other"],
}


@cache
def _data():
    try:
        return {**DEFAULTS, **json.loads(SOURCE.read_text(encoding="utf-8"))}
    except (OSError, ValueError):
        return dict(DEFAULTS)


def provider_on():
    """The named switch (OFF): BV_IDENTITY_PROVIDER=didit and the key, workflow and webhook secret present. While false no request leaves for the provider and every provider page answers 404."""
    return os.environ.get("BV_IDENTITY_PROVIDER") == PROVIDER and all(
        os.environ.get(name)
        for name in ("BV_DIDIT_API_KEY", "BV_DIDIT_WORKFLOW_ID", "BV_DIDIT_WEBHOOK_SECRET")
    )


def in_person_on():
    """A team member may record a check made in person (OFF, legal item 514)."""
    return _data().get("in_person_enabled") is True


def moment_on(moment):
    """A moment asks for a check only while the provider is on and the moment's flag is true."""
    return provider_on() and _data().get("moments", {}).get(moment) is True


def secret(name):
    return os.environ.get(f"BV_DIDIT_{name}", "")


def host():
    return _data()["provider_host"].rstrip("/")


def tolerance():
    return _data()["webhook_tolerance_seconds"]


def timeout():
    return _data()["request_timeout_seconds"]


def document_types():
    return tuple(_data()["document_types"])
