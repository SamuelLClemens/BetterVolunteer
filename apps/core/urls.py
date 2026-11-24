"""Core URLs under a language prefix: the Countries page and the staff-only style guide (the health check has no prefix and lives in config/urls.py)."""

from django.urls import path

from . import views

app_name = "core"
urlpatterns = [
    path("countries/", views.countries, name="countries"),
    path("styleguide/", views.styleguide, name="styleguide"),
    path("styleguide/directions/<slug:look>/", views.look_direction, name="look_direction"),
]
