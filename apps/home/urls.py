"""URLs for the member home, mounted under each language prefix (path and name: docs/SITEMAP.md)."""

from django.urls import path

from . import views

app_name = "home"
urlpatterns = [path("home/", views.index, name="index")]
