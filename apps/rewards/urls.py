"""URLs for the member Rewards page and its saved choices, the Donate page, Perks near me and the business's pledge and Scan pages, mounted under each language prefix (paths and names: docs/SITEMAP.md)."""

from django.urls import path

from . import team, views, walletviews

app_name = "rewards"
urlpatterns = [
    path("rewards/", views.mine, name="mine"),
    path("rewards/donate/", views.switch, name="switch"),
    path("rewards/choose/<int:level>/", views.choose, name="choose"),
    path("donate/", views.donate, name="donate"),
    path("perks/", views.perks, name="perks"),
    path("wallet/google/", walletviews.google, name="wallet_google"),
    path("o/<slug:org>/manage/offers/", team.offers, name="offers"),
    path("o/<slug:org>/manage/scan/", team.scan_page, name="scan"),
]
