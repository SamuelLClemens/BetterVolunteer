"""Markets (slice L5a): the two country versions of the site, Israel and the United States (docs/LAUNCH.md D1). The market is the visitor's explicit choice kept in a functional cookie, else a guess from the browser's language and region, else the default; it decides which languages the menu offers and the default country of search, registration, Log hours, Explore and Perks. The values are data/markets.json (DRAFT)."""

import json
from functools import cache
from pathlib import Path

from django.conf import settings
from django.utils.translation.trans_real import parse_accept_lang_header

from apps.orgs.models import COUNTRIES

from . import languages

SOURCE = Path(__file__).resolve().parent.parent.parent / "data" / "markets.json"
# Written only by the country switch (views.market), after an explicit choice: it holds "IL" or "US" and nothing else (legal item 40).
COOKIE = "bv_market"
AUTO = "auto"  # the switch's "use my browser's settings": the cookie is removed


@cache
def config():
    return json.loads(SOURCE.read_text(encoding="utf-8"))


MARKETS = tuple(config()["markets"])  # menu order: the default first
DEFAULT_MARKET = config()[
    "default"
]  # nothing says where the visitor is: the United States (owner, 2026-11-06)


def name(market):
    """The market's name in the page's language: the country's name."""
    return dict(COUNTRIES)[market]


def offered(market):
    """The language codes a market offers, its default first, whether live or not."""
    return tuple(config()["markets"][market]["languages"])


def live_in(market):
    """The market's languages that are live: the ones its menu shows."""
    return tuple(code for code in offered(market) if languages.is_live(code))


def default_language(market):
    """The language a visitor of this market gets when nothing else says: the first live one it offers, English at worst."""
    return next(iter(live_in(market)), languages.SOURCE_LANGUAGE)


def menu_languages(market, current):
    """Menu order: the market's live languages, then the page's own language if that is live in another market only. A draft language never appears."""
    shown = live_in(market)
    return shown + ((current,) if languages.is_live(current) and current not in shown else ())


@cache
def _only_here():
    """Languages that name one market: the default language of one market that no other market offers (he is Israel's). English and the rest tell nothing."""
    markets = config()["markets"]
    return {
        entry["languages"][0]: code
        for code, entry in markets.items()
        if not any(
            entry["languages"][0] in other["languages"]
            for other_code, other in markets.items()
            if other_code != code
        )
    }


def chosen(request):
    """The market the visitor chose with the switch, or None."""
    value = request.COOKIES.get(COOKIE, "")
    return value if value in MARKETS else None


def guessed(request):
    """The market the browser's language points to, or None: a region of a market (en-IL, he-IL) counts first, then a language only one market offers. en-US or plain English says nothing."""
    for tag, _quality in parse_accept_lang_header(request.META.get("HTTP_ACCEPT_LANGUAGE", "")):
        language, _, region = tag.lower().partition("-")
        if region.upper() in MARKETS:
            return region.upper()
        if language in _only_here():
            return _only_here()[language]
    return None


def of(request):
    """The visitor's market, worked out once per request (the menus, the launch gates and the page share it)."""
    if not hasattr(request, "_bv_market"):
        request._bv_market = chosen(request) or guessed(request) or DEFAULT_MARKET
    return request._bv_market


def cookie_settings():
    """How the functional cookie is written: HTTPS-only where the site is, never readable by scripts, not sent with other sites' forms, for cookie_days."""
    return {
        "max_age": config()["cookie_days"] * 24 * 60 * 60,
        "secure": settings.SESSION_COOKIE_SECURE,
        "httponly": True,
        "samesite": "Lax",
    }
