"""Public pages: the landing page (the nonprofit and business pages are plain templates in urls.py)."""

from django.conf import settings
from django.shortcuts import redirect, render
from django.templatetags.static import static

from apps.accounts.services import start_url


def home(request):
    """Landing page (the crowd hero is local-only until licensed); signed-in people go to their start page."""
    if request.user.is_authenticated:
        return redirect(start_url(request.user))
    local_hero = settings.BASE_DIR / "local-assets" / "hero.jpg"
    hero_url = static("local/hero.jpg") if settings.DEBUG and local_hero.exists() else None
    return render(request, "pages/home.html", {"hero_url": hero_url})
