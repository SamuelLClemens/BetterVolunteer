"""URLs for the member card, mounted under each language prefix (paths and names: docs/SITEMAP.md); the ladder is `pages:levels` and the verify short links are in config/urls.py."""

from django.urls import path

from . import views

app_name = "levels"
urlpatterns = [
    path("card/", views.card, name="card"),
]
