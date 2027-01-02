"""Search and share (slice L4): the site's one public address, a page's canonical link, its versions in the live languages, the link-preview image and, while data/seo.json switches it on, the site-wide Organization and WebSite JSON-LD, as the page head and the sitemap use them."""

from django.conf import settings
from django.templatetags.static import static
from django.urls import translate_url
from django.utils.translation import get_language, gettext

from . import data
from .languages import draft_in, live_languages

IMAGE = "core/img/og-card.png"  # 1200 by 630, made from the logo by scripts/make_og_card.py
IMAGE_WIDTH, IMAGE_HEIGHT = 1200, 630
LOGO = "core/img/icon-512.png"  # the square logo search engines show beside the name
# Open Graph names a language with a region; the site has none, so each language gets its commonest one.
LOCALES = {
    "en": "en_US",
    "he": "he_IL",
    "ar": "ar_AR",
    "ru": "ru_RU",
    "es": "es_LA",
    "fr": "fr_FR",
    "pt-br": "pt_BR",
    "de": "de_DE",
    "zh-hans": "zh_CN",
    "hi": "hi_IN",
    "vi": "vi_VN",
    "tl": "tl_PH",
    "ko": "ko_KR",
    "uk": "uk_UA",
    "am": "am_ET",
}
# What search engines are asked to keep out. `*` is any text, so one line covers every language prefix (/en/admin/, /he/admin/, ...).
# A listed unclaimed page is also noindex in its own headers (docs/LAUNCH.md D6); the line saves the crawl of a million register entries.
DISALLOWED = (
    "/*/admin/",
    "/*/accounts/",
    "/*/settings/",
    "/*/login/",
    "/*/join/",
    "/*/o/*/manage/",
    "/*/calendar/?",  # BV-CRAWL2: the endless date, view and filter addresses; the plain calendar page stays open
    "/*/nonprofits/find/",
    "/*/nonprofits/browse/",
    "/*/nonprofits/*/*/",
)

REGISTER_PAGES = "/*/nonprofits/*/*/"


def disallowed():
    """The robots lines in force. While `index_unclaimed` (data/enrichment.json) is off, every register page is disallowed; once it is on they are crawlable, so that a page with real content can be read and indexed and one without it is read as `noindex`, and only the browse pages the removal form and the hours form stay out."""
    from apps.orgs.enrich.config import settings as enrichment  # noqa: PLC0415

    if not enrichment().index_unclaimed:
        return DISALLOWED
    kept = tuple(rule for rule in DISALLOWED if rule != REGISTER_PAGES)
    return kept + (
        "/*/nonprofits/*/browse/",
        "/*/nonprofits/*/*/removal/",
        "/*/nonprofits/*/*/hours/",
    )


def allowed():
    """Lines that keep the old Israeli register and browse pages crawlable on the United States host while they redirect (CS3), so a crawler can read the 301 and learn the new address; the sitemap no longer lists them. Longer than the rules that block them, so they win."""
    from apps.countrysplit import redirects  # noqa: PLC0415

    from . import markets  # noqa: PLC0415

    if (
        markets.single()
    ):  # BV-SEP1: a one-country site names no other country, not even in robots.txt
        return ()
    return tuple(f"/*/nonprofits/{c}/browse/" for c in redirects.hidden()) + tuple(
        f"/*/nonprofits/{c}/*/" for c in redirects.hidden()
    )


def origin(request):
    """The address every canonical link, link preview and the sitemap name: the main address where one is set (in production the passkey host, bettervolunteer.org), else the address the request came to."""
    host = settings.SITE_HOST or settings.WEBAUTHN_RP_ID  # CS2: an instance names its own host
    return f"https://{host}" if host else f"{request.scheme}://{request.get_host()}"


def hreflang(code):
    """A Django language code as the language tag search engines read: pt-br is pt-BR, zh-hans is zh-Hans."""
    first, *rest = code.split("-")
    return "-".join([first, *(part.title() if len(part) == 4 else part.upper() for part in rest)])


def structured_data_on():
    """The switch `structured_data` in data/seo.json, OFF by default; a file that is missing or cannot be read means OFF."""
    try:
        return data.load("seo").get("structured_data") is True
    except (OSError, ValueError, AttributeError):
        return False


def site_data(base):
    """The Organization and the WebSite as one schema.org graph: the name, the home address and the logo. No person, street or social account."""
    name, home = gettext("Better Volunteer"), f"{base}/"
    org = {"@type": "Organization", "@id": f"{home}#organization", "name": name, "url": home}
    org["logo"] = base + static(LOGO)
    site = {"@type": "WebSite", "@id": f"{home}#website", "name": name, "url": home}
    site["inLanguage"] = hreflang(get_language() or "en")
    site["publisher"] = {"@id": org["@id"]}
    return {"@context": "https://schema.org", "@graph": [org, site]}


def tags(request):
    """What the page head needs: this page's canonical address (no query string), the same page in each live language plus the default, the preview image and the locale. A page that is not there (404) has none of them; a page in a draft language says noindex and keeps only the preview tags."""
    if getattr(request, "_bv_not_found", False):
        return {"page": False}
    base = origin(request)
    live = live_languages()
    versions = {code: base + translate_url(request.path, code) for code in live}
    noindex = bool(draft_in(request.path_info))
    structured = ""
    if structured_data_on() and not noindex:
        from apps.events.schema import as_script  # noqa: PLC0415  (one escaper for every JSON-LD block)

        structured = as_script(site_data(base))
    return {
        "page": True,
        # A page in a draft language is not offered to search (docs/LAUNCH.md D3): noindex, and no canonical or versions to consolidate.
        "noindex": noindex,
        "structured_data": structured,
        "canonical": base + request.path,
        "alternates": [{"code": hreflang(code), "url": url} for code, url in versions.items()],
        "x_default": versions[live[0]],
        "image": base + static(IMAGE),
        "image_width": IMAGE_WIDTH,
        "image_height": IMAGE_HEIGHT,
        "locale": LOCALES.get(get_language() or "en", "en_US"),
    }
