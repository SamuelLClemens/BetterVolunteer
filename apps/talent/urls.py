"""URLs for talent search, mounted under each language prefix (paths and names: docs/SITEMAP.md). There is no download route of any kind."""

from django.urls import path

from . import views

app_name = "talent"
urlpatterns = [
    path("talent/", views.mine, name="mine"),
    path("talent/save/", views.save, name="save"),
    path("talent/find/<slug:slug>/", views.find, name="find"),
    path("talent/find/<slug:slug>/write/", views.write, name="write"),
]
