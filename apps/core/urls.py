"""Core URLs under a language prefix: the Countries page and the staff-only style guide (the health check has no prefix and lives in config/urls.py)."""

from django.urls import path

from . import app_views, views

app_name = "core"
urlpatterns = [
    path("countries/", views.countries, name="countries"),
    path(
        "offline/", app_views.offline, name="offline"
    ),  # shown by the service worker with no network
    path(
        "app/card/", app_views.card, name="card"
    ),  # the member's next volunteer day, for their own device
    path("styleguide/", views.styleguide, name="styleguide"),
    path("styleguide/directions/<slug:look>/", views.look_direction, name="look_direction"),
]
