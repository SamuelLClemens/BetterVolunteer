"""Public pages: the landing page (the nonprofit and business pages are plain templates in urls.py)."""

from django.conf import settings
from django.shortcuts import render
from django.templatetags.static import static


def home(request):
    """Home page; the archived crowd hero appears only in local development until it is licensed."""
    local_hero = settings.BASE_DIR / "local-assets" / "hero.jpg"
    hero_url = static("local/hero.jpg") if settings.DEBUG and local_hero.exists() else None
    return render(request, "pages/home.html", {"hero_url": hero_url})
