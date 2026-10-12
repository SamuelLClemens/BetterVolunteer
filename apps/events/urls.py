"""URLs for volunteer days, mounted under each language prefix (planned paths and names: docs/SITEMAP.md)."""

from django.urls import path

from . import views

app_name = "events"
urlpatterns = [path("opportunities/", views.opportunities, name="list")]
