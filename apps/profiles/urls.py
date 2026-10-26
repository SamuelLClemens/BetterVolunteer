"""URLs for the contributions profile, mounted under each language prefix (paths and names: docs/SITEMAP.md)."""

from django.urls import path

from . import views

app_name = "profiles"
urlpatterns = [
    path("profile/", views.me, name="me"),
    path("profile/visibility/", views.visibility, name="visibility"),
    path("u/<slug:handle>/", views.detail, name="detail"),
]
