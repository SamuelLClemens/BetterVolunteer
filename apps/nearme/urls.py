"""URLs for near-me search, mounted under each language prefix (paths and names: docs/SITEMAP.md)."""

from django.urls import path

from . import views

app_name = "nearme"
urlpatterns = [
    path("near-me/", views.search, name="search"),
    path("o/<slug:org>/manage/causes/", views.causes, name="causes"),
]
