"""The founder's draft numbers for notices, read once from data/notify.json (DRAFT: founder to confirm), and the site's address for emailed links."""

import json
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from django.conf import settings

SOURCE = Path(__file__).resolve().parent.parent.parent / "data" / "notify.json"


@dataclass(frozen=True)
class Limits:
    emails_per_day: int  # notice emails sent in one UTC day, at most
    resend_per_day: (
        int  # what Resend Free allows in all (shared with Mekong); shown to staff beside the count
    )
    shown: int  # notices listed on a member's page


@cache
def limits():
    data = json.loads(SOURCE.read_text(encoding="utf-8"))
    return Limits(
        emails_per_day=min(data["notice_emails_per_day"], data["resend_free_per_day"]),
        resend_per_day=data["resend_free_per_day"],
        shown=data["notices_shown"],
    )


def base_url():
    """Where emailed links point: the passkey host (bettervolunteer.org in production), else the local dev server."""
    host = settings.WEBAUTHN_RP_ID
    return f"https://{host}" if host else "http://127.0.0.1:8770"
