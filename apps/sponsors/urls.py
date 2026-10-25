"""URLs for sponsors, mounted under each language prefix. The plans page itself sits in apps/pages/urls.py (`pages:plans`, docs/SITEMAP.md)."""

from django.urls import path

from . import views

app_name = "sponsors"
urlpatterns = [path("plans/choose/", views.choose, name="choose")]
