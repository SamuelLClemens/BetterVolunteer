"""URLs of credentials under each language prefix (paths and names: docs/SITEMAP.md). The public address of a credential and the issuer's profile sit outside the prefixes (config/urls.py), so a credential's id never changes with the language."""

from django.urls import path

from . import views

app_name = "credentials"
urlpatterns = [
    path("credentials/", views.index, name="index"),
    path("credentials/get/", views.get, name="get"),
    path("credentials/present/", views.present, name="present"),
    path("credentials/<str:token>/share/", views.share, name="share"),
]
