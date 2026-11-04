"""URL for stored images, mounted outside the language prefixes so one image has one address (path and name: docs/SITEMAP.md)."""

from django.urls import path

from . import views

app_name = "media"
urlpatterns = [
    path("images/<str:key>/", views.image, name="image"),
]
