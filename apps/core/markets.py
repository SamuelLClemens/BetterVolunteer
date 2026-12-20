"""Markets (slice L5a): the two country versions of the site, Israel and the United States (docs/LAUNCH.md D1). The market is the visitor's explicit choice kept in a functional cookie, else a guess from the browser's language and region, else the default; it decides which languages the menu offers and the default country of search, registration, Log hours, Explore and Perks. The values are data/markets.json and data/countries/<cc>/market.json (DRAFT)."""

from functools import cache
from zoneinfo import ZoneInfo

from django.conf import settings
from django.utils import timezone
from django.utils.translation.trans_real import parse_accept_lang_header

from apps.orgs.models import COUNTRIES

from . import bridge, data, languages

# Written only by the country switch (views.market), after an explicit choice: it holds "IL" or "US" and nothing else (legal item 40).
COOKIE = "bv_market"
AUTO = "auto"  # the switch's "use my browser's settings": the cookie is removed
# The clock a country's "today" is read on (the United States by its Eastern clock); the server itself runs on UTC.
ZONES = {"IL": "Asia/Jerusalem", "US": "America/New_York"}


@cache
def config():
    """The shared file (the default market, the cookie's lifetime, the markets in menu order) with each market's own entry from data/countries/<cc>/market.json (slice CS4). Both are read whichever country this deploy serves, so the two-market site and an instance see the same markets."""
    shared = data.load("markets", "")
    return {**shared, "markets": {code: data.load("market", code) for code in shared["markets"]}}


MARKETS = tuple(config()["markets"])  # menu order: the default first
DEFAULT_MARKET = config()[
    "default"
]  # nothing says where the visitor is: the United States (owner, 2026-11-06)


def today(market):
    """Today's date in the market's own country: on UTC an American evening is already tomorrow, so a calendar would mark the wrong day."""
    return timezone.now().astimezone(ZoneInfo(ZONES.get(market, "UTC"))).date()


def name(market):
    """The market's name in the page's language: the country's name."""
    return dict(COUNTRIES)[market]


def offered(market):
    """The language codes a market offers, its default first, whether live or not."""
    return tuple(config()["markets"][market]["languages"])


def live_in(market):
    """The market's languages that are live."""
    return tuple(code for code in offered(market) if languages.is_live(code))


def draft_default(market):
    """True where the market's default language (the first it offers) stands in while it is a draft: only a deploy that serves this market alone (BV_COUNTRY) and whose entry in data/markets.json says `default_may_be_draft`. The Israeli site reads Hebrew first (owner, 2026-11-13). The two-market site never does, so a draft is never chosen there."""
    return (
        bool(instance())
        and market == instance()
        and bool(config()["markets"][market].get("default_may_be_draft"))
    )


def shown_in(market):
    """The languages the market's menu lists, default first: the live ones it offers, and its default one even as a draft where that stands in."""
    standing = offered(market)[:1] if draft_default(market) else ()
    return tuple(code for code in offered(market) if languages.is_live(code) or code in standing)


def default_language(market):
    """The language a visitor of this market gets when nothing else says: the first one its menu lists (the first live one it offers, or the default that stands in as a draft), English at worst."""
    return next(iter(shown_in(market)), languages.SOURCE_LANGUAGE)


def menu_languages(market, current):
    """Menu order: the market's languages from `shown_in`, then the page's own language if that is live in another market only. A draft language appears only as the default that stands in, unless `menu_drafts` is on: then the menu lists every language of the site, the market's own first."""
    if languages.menu_drafts():
        return tuple(dict.fromkeys(offered(market) + tuple(code for code, _ in settings.LANGUAGES)))
    shown = shown_in(market)
    return shown + ((current,) if languages.is_live(current) and current not in shown else ())


@cache
def _only_here():
    """Languages that name one market: the default language of one market that is not the default of another (he is Israel's). Every market offers every language since 2026-12-20 (BV-LANG2), so offering no longer tells; English and the rest tell nothing."""
    markets = config()["markets"]
    return {
        entry["languages"][0]: code
        for code, entry in markets.items()
        if entry["languages"][0] != settings.LANGUAGE_CODE
        and not any(
            entry["languages"][0] == other["languages"][0]
            for other_code, other in markets.items()
            if other_code != code
        )
    }


def instance():
    """The country this deploy serves (BV_COUNTRY, slice CS1), or "" while both markets are served."""
    return settings.BV_COUNTRY


def single():
    """True on a site that shows one country only: an instance (BV_COUNTRY), or the United States site once the country switch is gone (door_only, BV-SEP1). Such a site names the other country nowhere except the country map."""
    return bool(instance() or bridge.door_only())


def default_market():
    """The market nobody chose: the instance's country, else the United States."""
    return instance() or DEFAULT_MARKET


def others():
    """The markets this deploy must not show: every other country in instance mode, none otherwise."""
    return tuple(code for code in MARKETS if code != instance()) if instance() else ()


def chosen(request):
    """The market the visitor chose with the switch, or None; an instance has no choice to make."""
    if instance() or bridge.door_only():  # package E: with the switch gone nobody chooses here
        return None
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
        # An instance (CS1) is its country: the cookie and the browser's language decide nothing.
        # Package E (door_only): the browser's language no longer picks the country either; the map door is the way to the other site.
        guess = None if bridge.door_only() else guessed(request)
        request._bv_market = instance() or chosen(request) or guess or DEFAULT_MARKET
    return request._bv_market


def bare_language(request):
    """The language of an address that names none. Where the market's default stands in as a draft it is that default whatever the browser says (the Israeli site reads Hebrew, and the visitor picks English in the menu: owner, 2026-11-13); elsewhere the first live language of the browser's list, then the market's default."""
    market = of(request)
    if draft_default(market):
        return default_language(market)
    return languages.from_browser(request) or default_language(market)


def cookie_settings():
    """How the functional cookie is written: HTTPS-only where the site is, never readable by scripts, not sent with other sites' forms, for cookie_days."""
    return {
        "max_age": config()["cookie_days"] * 24 * 60 * 60,
        "secure": settings.SESSION_COOKIE_SECURE,
        "httponly": True,
        "samesite": "Lax",
    }
