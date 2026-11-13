"""URLs for sponsors, mounted under each language prefix. The plans page itself sits in apps/pages/urls.py (`pages:plans`, docs/SITEMAP.md); the ad-free page is `sponsors:adfree` (S1, OFF in data/revenue.json)."""

from django.urls import path

from . import views

app_name = "sponsors"
urlpatterns = [
    path("plans/choose/", views.choose, name="choose"),
    path("ad-free/", views.adfree, name="adfree"),
    path("ad-free/start/", views.adfree_start, name="adfree_start"),
]
