"""Public pages: the landing page (the nonprofit and business pages are plain templates in urls.py)."""

from django.shortcuts import redirect, render

from apps.accounts.services import start_url


def home(request):
    """Landing page with the crowd hero; signed-in people go to their start page."""
    if request.user.is_authenticated:
        return redirect(start_url(request.user))
    return render(request, "pages/home.html")
