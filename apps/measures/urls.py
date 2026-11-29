"""URLs of the staff measures page and the public Impact and Donate page (DN1), under each language prefix (path and name: docs/SITEMAP.md)."""

from django.urls import path

from . import views

app_name = "measures"
urlpatterns = [
    path("measures/", views.staff, name="staff"),
    path("impact/", views.impact, name="impact"),
]
