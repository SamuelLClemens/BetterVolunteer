"""URLs of the benefit engine's pages, mounted under each language prefix (paths and names: docs/SITEMAP.md): the offers wall, Claim, Donate and the answer to a nomination and the voucher page for members, the redeem page for a business's team, List an offer and Withdraw for a business, nominations for a referral partner."""

from django.urls import path

from . import partner, team, views, voucherviews

app_name = "benefits"
urlpatterns = [
    path("rewards/offers/", views.offers_wall, name="wall"),
    path("rewards/offers/<int:pk>/claim/", views.claim, name="claim"),
    path("rewards/offers/<int:pk>/donate/", views.donate, name="donate"),
    path("rewards/vouchers/<int:pk>/", voucherviews.show, name="voucher"),
    path("rewards/redeem/", voucherviews.redeem_find, name="redeem"),
    path("rewards/redeem/<str:token>/", voucherviews.redeem_unit, name="redeem_unit"),
    path("rewards/nominations/<int:pk>/", views.nomination, name="nomination"),
    path("o/<slug:org>/manage/offers/new/", team.new, name="new"),
    path("o/<slug:org>/manage/offers/<int:pk>/withdraw/", team.withdraw, name="withdraw"),
    path("o/<slug:org>/manage/referrals/", partner.referrals, name="referrals"),
    path("o/<slug:org>/manage/referrals/<int:pk>/end/", partner.referral_end, name="referral_end"),
]
