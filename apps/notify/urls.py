"""URLs for notices, mounted under each language prefix (paths and names: docs/SITEMAP.md)."""

from django.urls import path

from . import views

app_name = "notify"
urlpatterns = [
    path("notices/", views.notices, name="list"),
    path("notices/read/", views.read_all, name="read_all"),
    path("notices/<int:pk>/read/", views.read, name="read"),
    path("settings/notices/", views.preferences, name="preferences"),
]
