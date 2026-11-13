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
    messages_per_event: int = 3  # team messages to one day's volunteers in 24 hours (L8b)
    messages_per_org: int = 10  # team messages from one nonprofit in one UTC day (L8b)
    message_length: int = 500  # characters in one message (L8b)


@cache
def limits():
    data = json.loads(SOURCE.read_text(encoding="utf-8"))
    return Limits(
        emails_per_day=min(data["notice_emails_per_day"], data["resend_free_per_day"]),
        resend_per_day=data["resend_free_per_day"],
        shown=data["notices_shown"],
        messages_per_event=data.get("day_messages_per_event_per_day", 3),
        messages_per_org=data.get("day_messages_per_org_per_day", 10),
        message_length=data.get("day_message_length", 500),
    )


def base_url():
    """Where emailed links point: the passkey host (bettervolunteer.org in production), else the local dev server."""
    host = (
        settings.SITE_HOST or settings.WEBAUTHN_RP_ID
    )  # CS2: an instance emails links to its own host
    return f"https://{host}" if host else "http://127.0.0.1:8770"
