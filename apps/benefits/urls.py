"""URLs of the benefit engine's pages, mounted under each language prefix (paths and names: docs/SITEMAP.md): the offers wall and Claim for members, List an offer and Withdraw for a business."""

from django.urls import path

from . import team, views

app_name = "benefits"
urlpatterns = [
    path("rewards/offers/", views.offers_wall, name="wall"),
    path("rewards/offers/<int:pk>/claim/", views.claim, name="claim"),
    path("o/<slug:org>/manage/offers/new/", team.new, name="new"),
    path("o/<slug:org>/manage/offers/<int:pk>/withdraw/", team.withdraw, name="withdraw"),
]
