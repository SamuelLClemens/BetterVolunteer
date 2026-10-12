"""Template context for the shell: navigation items and this page's address in every language."""

from django.conf import settings
from django.urls import reverse, translate_url
from django.utils.translation import get_language, get_language_info

from .nav import NAV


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
    nav = [
        {"label": item.label, "url": reverse(item.url_name) + item.anchor, "icon": item.icon}
        for item in NAV
    ]
    short = (get_language() or "en").split("-")[0].upper()
    return {"alternates": alternates, "nav": nav, "lang_short": short}
