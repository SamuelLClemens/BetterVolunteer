"""URL of the staff measures page, under each language prefix (path and name: docs/SITEMAP.md)."""

from django.urls import path

from . import views

app_name = "measures"
urlpatterns = [
    path("measures/", views.staff, name="staff"),
]
