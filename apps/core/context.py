"""Template context for the shell: navigation for this person's context, the launch gates and languages of their market, the country switch, the page's colour track, this page's address in each language the menu offers and the tags search engines and link previews read (`seo`)."""

from django.conf import settings
from django.urls import reverse, translate_url
from django.utils.translation import get_language, get_language_info

from . import bridge, flags, installable, markets, release, seo
from .launch import gates_for
from .nav import ACCOUNT_MENU, context_of, current, existing, items_for, next_query, track_of


def _show(item, gates):
    """Where a menu item shows: while a launch gate is closed its tabs are missing, so the pages a visitor can open take their places in the phone bar. Calendar opens on the market's observances (package D) before Explore opens; until Explore does, it keeps to the header so the bar keeps four tabs (J2 measured a fifth clipping labels at 375 px)."""
    if item.fills and not getattr(gates, item.fills):
        return "all"
    if item.gate == "calendar" and not gates.days:
        return "header"
    return item.show


def _country_links():
    """On a one-country site (CS1): the other live countries' own sites, from the static host table; none otherwise or once door_only has removed the switch."""
    if not markets.instance() or bridge.door_only():
        return []
    return [
        {"code": code, "name": markets.name(code), "url": f"https://{host}/"}
        for code in markets.MARKETS
        if code != markets.instance() and (host := bridge.host(code))
    ]


def shell(request):
    # An address that leads nowhere (the 404 page) has no versions in other languages: each language's link goes to its home page.
    path = (
        reverse("pages:home")
        if getattr(request, "_bv_not_found", False)
        else request.get_full_path()
    )
    market = markets.of(request)
    alternates = []
    # The menu offers the market's live languages (and this page's own when it is live); a draft language is never listed.
    for code in markets.menu_languages(market, get_language() or "en"):
        info = get_language_info(code)
        alternates.append(
            {
                "code": code,
                "name": info["name_local"],
                "dir": "rtl" if info["bidi"] else "ltr",
                "url": translate_url(path, code),
                "flag": flags.flag_for(code),
            }
        )
    gates = gates_for(request)
    items = items_for(context_of(request), getattr(request, "org", None), gates)
    here = current(request.path, [url for _item, url in items])
    next_qs = next_query(request)
    nav = [
        {
            "label": item.label,
            "bar_label": item.short or item.label,
            "url": url + next_qs if item.url_name == "accounts:login" else url,
            "icon": item.icon,
            "show": _show(item, gates),
            "emphasis": item.emphasis,
            "current": url == here,
        }
        for item, url in items
    ]
    bar = [entry for entry in nav if entry["show"] != "header"]
    short = (get_language() or "en").split("-")[0].upper()
    account_menu = (
        [
            {"label": item.label, "url": url, "url_name": item.url_name}
            for item, url in existing(ACCOUNT_MENU)
            if not item.gate or getattr(gates, item.gate)
        ]
        if getattr(request, "user", None) is not None and request.user.is_authenticated
        else []
    )
    # F1: this device keeps a member's card only while the switch is on; otherwise the page asks the app script to delete any kept one.
    member = (
        installable.member_key(getattr(request, "user", None)) if installable.card_enabled() else ""
    )
    return {
        "release": release.version(),
        "card_member": member,
        "card_url": reverse("core:card") if member else "",
        "alternates": alternates,
        "market": market,
        "market_choices": [  # an instance (CS1) has no switch, nor any site once door_only is on (package E)
            {"code": code, "name": markets.name(code), "current": code == market}
            for code in (() if markets.instance() or bridge.door_only() else markets.MARKETS)
        ],
        "country_links": _country_links(),
        "flag": flags.flag_for(get_language() or "en"),
        "market_chosen": markets.chosen(request) is not None,
        "market_next": path,
        "account_menu": account_menu,
        "gates": gates,
        "invite_only": settings.INVITE_ONLY,
        "nonprofit_open": settings.NONPROFIT_OPEN,  # nonprofits may join ahead of volunteers (L8a)
        "next_query": next_qs,
        "track": track_of(request),  # the colour theme of this page (TR1): data-track on <body>
        "nav_top": [entry for entry in nav if entry["show"] != "bar"],
        "nav_bar": bar if len(bar) >= 2 else [],  # one tab is not navigation
        "lang_short": short,
        "seo": seo.tags(request),
    }
