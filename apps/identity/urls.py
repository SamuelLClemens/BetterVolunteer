"""URLs of identity checks under each language prefix (paths and names: docs/SITEMAP.md). The provider's webhook sits outside the prefixes (config/urls.py)."""

from django.urls import path

from . import views

app_name = "identity"
urlpatterns = [
    path("identity/", views.index, name="index"),
    path("identity/start/", views.start, name="start"),
    path("o/<slug:org>/manage/identity/", views.team, name="team"),
]
