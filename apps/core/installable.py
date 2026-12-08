"""The installable app (slice F1): the opaque member key the page uses to name the member's offline cache, the offline card of the next volunteer day, the switch that turns the card off and the files the service worker keeps for the offline page."""

import hashlib
import hmac

from django.conf import settings
from django.templatetags.static import static
from django.urls import reverse
from django.utils import translation
from django.utils.formats import date_format
from django.utils.timezone import localtime

from . import data

CARD_KEY = (
    "/app/card.json"  # the address the card is stored under in the member's cache (never fetched)
)
FONTS = (
    "fonts/inter-latin.woff2",
    "fonts/noto-sans-hebrew.woff2",
    "fonts/noto-sans-arabic-400.woff2",
    "fonts/noto-sans-devanagari-400.woff2",
)
ASSETS = (
    "css/tokens.css",
    "css/fonts.css",
    "css/base.css",
    "core/offline.css",
    "core/offline.js",
    "core/img/logo-interim-96.png",
    "core/img/logo-interim-68.png",
    "core/img/logo-interim-34.webp",
    "core/img/logo-interim-68.webp",
    "core/img/logo-interim-102.webp",
    *FONTS,
)


def card_enabled():
    """True while the offline card may be kept on a member's device (data/app.json `offline_card_enabled`)."""
    return bool(data.load("app")["offline_card_enabled"])


def member_key(user):
    """A short opaque name for this member's offline cache: a keyed hash of their id, so it says nothing about them. Empty for a visitor."""
    if user is None or not user.is_authenticated:
        return ""
    digest = hmac.new(settings.SECRET_KEY.encode(), f"member:{user.pk}".encode(), hashlib.sha256)
    return digest.hexdigest()[:16]


def card(user):
    """The member's next volunteer day as plain text for the offline card, or None. The address shows only where the day's own page would show it to this member."""
    from apps.events.roles import site_visible
    from apps.events.services import next_for

    event = next_for(user) if user.is_authenticated else None
    if event is None:
        return None
    start = localtime(event.starts_at, event.tz)
    address = ""
    if not event.remote and site_visible(user, event):
        address = ", ".join(part for part in (event.venue_name, event.address, event.city) if part)
    return {
        "title": event.title,
        "org": event.org.name,
        "when": date_format(start, "DATETIME_FORMAT"),
        "address": address,
        "remote": event.remote,
        "ends_at": event.ends_at.isoformat(),
        "url": event.get_absolute_url(),
    }


def precache():
    """Every address the service worker keeps: the offline page in each language and the files it draws with."""
    shells = []
    for code, _name in settings.LANGUAGES:
        with translation.override(code):
            shells.append(reverse("core:offline"))
    return [*shells, *(static(name) for name in ASSETS)]
