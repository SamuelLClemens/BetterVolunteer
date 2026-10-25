"""URLs for the member Rewards page, mounted under each language prefix (path and name: docs/SITEMAP.md)."""

from django.urls import path

from . import views

app_name = "rewards"
urlpatterns = [path("rewards/", views.mine, name="mine")]
