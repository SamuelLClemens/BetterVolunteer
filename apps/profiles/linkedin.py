"""The LinkedIn "Add to profile" link of a public passport (slice C10b): LinkedIn's certification form opened from an address that carries the title, the issuer, this month and the passport's public address. LinkedIn's help page (a528030, read 2026-11-30) says Add to Profile no longer fills the form in, so the member may have to type the details; the address is unchanged. The address holds only the passport's own public link and fixed wording, so it carries nothing about the member that the page does not already show to everyone; nothing is sent from here and nothing is stored."""

from datetime import date
from urllib.parse import urlencode

from apps.quests import minors

from . import shareconfig

ADD = "https://www.linkedin.com/profile/add"  # LinkedIn's Add to Profile address; LinkedIn documents neither it nor these parameter names (read 2026-11-30); the owner confirms them (docs/PLAN.md, legal item 539)


def add_to_profile(user, passport_url, today=None):
    """The address that opens LinkedIn's form for this member's passport, or None while the switch is off or for a minor. `passport_url` is the passport's absolute public address; the caller offers this only when a visitor may open that page (a link to a page that answers 404 would be broken)."""
    if not shareconfig.linkedin_enabled() or minors.is_minor(user):
        return None
    name, organization = shareconfig.linkedin_words()
    today = today or date.today()
    query = {
        "startTask": "CERTIFICATION_NAME",
        "name": name,
        "organizationName": organization,
        "issueYear": today.year,
        "issueMonth": today.month,
        "certUrl": passport_url,
    }
    return f"{ADD}?{urlencode(query)}"
