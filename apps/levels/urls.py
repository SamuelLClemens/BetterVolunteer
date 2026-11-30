"""URLs for the member card, mounted under each language prefix (paths and names: docs/SITEMAP.md); the ladder is `pages:levels` and the verify short links are in config/urls.py."""

from django.urls import path

from . import printviews, views

app_name = "levels"
urlpatterns = [
    path("card/", views.card, name="card"),
    path("card/print/", printviews.page, name="card_print"),
    path("card/print/reissue/", printviews.reissue, name="card_reissue"),
]
