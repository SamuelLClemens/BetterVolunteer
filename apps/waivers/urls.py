"""URLs of waivers (slice C14), mounted under each language prefix (paths and names: docs/SITEMAP.md)."""

from django.urls import path

from . import teamviews, views

app_name = "waivers"
urlpatterns = [
    path("opportunities/<int:pk>/waiver/", views.accept, name="accept"),
    path("o/<slug:org>/manage/waivers/", teamviews.page, name="manage"),
    path("o/<slug:org>/manage/waivers/days/<int:event>/", teamviews.day, name="day"),
]
