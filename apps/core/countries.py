"""The Countries page (slice CS4, docs/MASTER-PLAN.md 6.6): each country Better Volunteer runs in, the languages its site offers and where to go to reach it. On a country's own site (BV_COUNTRY) its card says so and the other cards lead to those countries' own addresses; while one deploy still serves both countries (BV_COUNTRY unset) each card is the country switch, so nobody is sent to an address that does not yet hold their data."""

from django.urls import NoReverseMatch, reverse
from django.utils.http import urlencode
from django.utils.translation import get_language_info

from . import bridge, languages, markets


def offered(entry):
    """The languages a country's site offers people now, its default first: the live ones, and its default one while it is a draft where the country's file says the site stands it in (Israel, Hebrew)."""
    stands_in = bool(entry.get("default_may_be_draft"))
    return [
        code
        for position, code in enumerate(entry["languages"])
        if languages.is_live(code) or (position == 0 and stands_in)
    ]


def _direction(code):
    return "rtl" if get_language_info(code)["bidi"] else "ltr"


def entries(request):
    """One card for each country in menu order: its name, its product name there, the languages its site offers, whether it is this site, and what the card does (`home`: this is the site; `link`: go to the country's own address; `switch`: the country switch, while this deploy serves both)."""
    here, alone = markets.of(request), markets.instance()
    if not alone and bridge.door_only():
        # Package E: with the switch gone, this site is the default country's and every other card is a plain link to its own host.
        alone = here
    cards = []
    for code in markets.MARKETS:
        entry = markets.config()["markets"][code]
        action = "switch" if not alone else "home" if code == alone else "link"
        cards.append(
            {
                "code": code,
                "name": markets.name(code),
                "brand": entry["brand"],
                "brand_lang": entry["brand_lang"],
                "brand_dir": _direction(entry["brand_lang"]),
                "languages": [
                    {
                        "code": lang,
                        "name": get_language_info(lang)["name_local"],
                        "dir": _direction(lang),
                    }
                    for lang in offered(entry)
                ],
                "current": code == here,
                "action": action,
                "url": _link(code) if action == "link" else reverse("pages:home"),
            }
        )
    return cards


def _link(code):
    """The country's own home page from the static table (data/countries/<cc>/market.json), or "" for a host that is not a plain host name."""
    target = bridge.host(code)
    return f"https://{target}/" if target else ""


def world(cards):
    """The map door (package E) while its switch is on, else None: the drawing's size and a ring for each live country that has a place in data/bridge.json, linking where its card does (this site's home, else the country's own host)."""
    return drawing(cards) if bridge.map_on() else None


def drawing(cards):
    """The map's size and a ring for each live country that has a place in data/bridge.json, whatever the switch says."""
    sites = []
    for card in cards:
        place = bridge.settings().sites.get(card["code"])
        url = card["url"] if card["action"] in ("home", "link") else _link(card["code"])
        if place is None or not url:
            continue
        x, y = bridge.point(*place)
        sites.append(
            {
                "code": card["code"],
                "name": card["name"],
                "url": url,
                "x": x,
                "y": y,
                "label_x": x + 16,
                "label_y": y + 7,
            }
        )
    return {
        "width": bridge.WIDTH,
        "height": bridge.HEIGHT,
        "sites": sites,
        "names": ", ".join(str(card["name"]) for card in cards),
    }


def ask_url():
    """The waiting list with "Another country" chosen, or "" where the waiting list has no address."""
    try:
        return reverse("waitlist:join") + "?" + urlencode({"country": "other"})
    except NoReverseMatch:
        return ""


def settings_map(request):
    """The country map that is the last block of Settings (BV-CTRY1), the only place a one-country site shows the other country: the drawing (rings from data/bridge.json, whatever the map door's switch says) and a text list, one row for each country, whose other rows are plain links to that country's own site. None on a deploy that serves both countries with the switch on, where the country switch does that job."""
    if not (markets.instance() or bridge.door_only()):
        return None
    cards = entries(request)
    sites = drawing(cards)
    rows = [
        {"name": card["name"], "here": card["action"] == "home", "url": card["url"]}
        for card in cards
        if card["action"] == "home" or card["url"]
    ]
    return {"world": sites, "rows": rows}
