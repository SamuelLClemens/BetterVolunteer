"""The switch of the free WhatsApp invitations (slice WA1), read once from data/whatsapp_invites.json (DRAFT; legal item 600). A file that cannot be read keeps it off."""

import json
from functools import cache
from pathlib import Path

SOURCE = Path(__file__).resolve().parent.parent.parent / "data" / "whatsapp_invites.json"


@cache
def _data():
    try:
        return json.loads(SOURCE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def enabled():
    """Switch (OFF, legal item 600): the Invite via WhatsApp buttons."""
    return _data().get("enabled") is True
