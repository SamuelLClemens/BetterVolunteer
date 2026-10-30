"""URLs for the member Rewards page, Perks near me and the business's pledge and Scan pages, mounted under each language prefix (paths and names: docs/SITEMAP.md)."""

from django.urls import path

from . import team, views

app_name = "rewards"
urlpatterns = [
    path("rewards/", views.mine, name="mine"),
    path("perks/", views.perks, name="perks"),
    path("o/<slug:org>/manage/offers/", team.offers, name="offers"),
    path("o/<slug:org>/manage/scan/", team.scan_page, name="scan"),
]
