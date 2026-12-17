"""Which languages are live (slice L5a): the ones hreflang and the sitemap offer, and the menus too unless `menu_drafts` lists the drafts beside them (owner, 2026-12-17). data/languages.json is the only source; live means fully translated and reviewed (docs/LAUNCH.md D3). Every other language stays reachable by its address with noindex."""

from functools import cache

from django.conf import settings
from django.utils.translation import get_language_from_path, get_supported_language_variant
from django.utils.translation.trans_real import parse_accept_lang_header

from . import data

SOURCE_LANGUAGE = "en"  # the language the strings are written in; it needs no translation


@cache
def statuses():
    """Language code -> "live" or "draft", as data/languages.json says."""
    entries = data.load("languages")["languages"]
    return {code: entry["status"] for code, entry in entries.items()}


@cache
def menu_drafts():
    """True while the language menu also lists the draft languages. It changes the menu only: a draft stays out of search and is never chosen for a visitor."""
    return bool(data.load("languages").get("menu_drafts"))


def live_languages():
    """The live language codes in the order of settings.LANGUAGES, so English comes first and is the default."""
    return tuple(code for code, _name in settings.LANGUAGES if statuses().get(code) == "live")


def is_live(code):
    return code in live_languages()


def draft_in(path):
    """The draft language a path is written in (/he/events/ -> he), or None: the page is live, or has no language prefix."""
    code = get_language_from_path(path)
    return code if code and not is_live(code) else None


def from_browser(request):
    """The first live language in the browser's list, or None. A draft language is never chosen for a visitor: they reach it by the menu or by its address."""
    live = live_languages()
    for tag, _quality in parse_accept_lang_header(request.META.get("HTTP_ACCEPT_LANGUAGE", "")):
        try:
            code = get_supported_language_variant(tag.lower())
        except LookupError:
            continue
        if code in live:
            return code
    return None
