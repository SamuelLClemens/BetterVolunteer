"""Template context for the shell: navigation for this person's context and this page's address in every language."""

from django.conf import settings
from django.urls import translate_url
from django.utils.translation import get_language, get_language_info

from .nav import context_of, current, items_for


def shell(request):
    path = request.get_full_path()
    alternates = []
    for code, _name in settings.LANGUAGES:
        info = get_language_info(code)
        alternates.append(
            {
                "code": code,
                "name": info["name_local"],
                "dir": "rtl" if info["bidi"] else "ltr",
                "url": translate_url(path, code),
            }
        )
    items = items_for(context_of(request), getattr(request, "org", None))
    here = current(request.path, [url for _item, url in items])
    nav = [
        {
            "label": item.label,
            "url": url,
            "icon": item.icon,
            "show": item.show,
            "current": url == here,
        }
        for item, url in items
    ]
    bar = [entry for entry in nav if entry["show"] != "header"]
    short = (get_language() or "en").split("-")[0].upper()
    return {
        "alternates": alternates,
        "nav_top": [entry for entry in nav if entry["show"] != "bar"],
        "nav_bar": bar if len(bar) >= 2 else [],  # one tab is not navigation
        "lang_short": short,
    }
