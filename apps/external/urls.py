"""URLs for the organisation's calendar page, mounted under each language prefix (docs/SITEMAP.md)."""

from django.urls import path

from . import views

app_name = "external"
urlpatterns = [
    path("o/<slug:org>/manage/calendar/", views.feed, name="feed"),
    path("listed/<int:pk>/report/", views.report, name="report"),
]
