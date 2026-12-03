"""URLs of the giving pledges (slice BZ4), mounted under each language prefix (paths and names: docs/SITEMAP.md)."""

from django.urls import path

from . import drawviews, grantviews, payviews, views

app_name = "giving"
urlpatterns = [
    path("o/<slug:org>/manage/giving/", views.overview, name="manage"),
    path("o/<slug:org>/manage/giving/new/", views.edit, name="new"),
    path("o/<slug:org>/manage/giving/<int:pk>/", views.edit, name="edit"),
    path("o/<slug:org>/manage/giving/<int:pk>/submit/", views.submit, name="submit"),
    path("o/<slug:org>/manage/giving/<int:pk>/withdraw/", views.withdraw, name="withdraw"),
    path("rewards/free/", grantviews.grants, name="grants"),
    path("rewards/free/<int:pk>/claim/", grantviews.claim, name="grant_claim"),
    path("rewards/draws/", drawviews.draws, name="draws"),
    path("rewards/draws/<int:pk>/enter/", drawviews.enter, name="draw_enter"),
    path("rewards/draws/<int:pk>/leave/", drawviews.leave, name="draw_leave"),
    path("rewards/draws/answer/<int:pk>/", drawviews.answer, name="draw_answer"),
    path("donate/money/", payviews.donate, name="donate_money"),
    path("donate/money/checkout/", payviews.checkout, name="donate_checkout"),
    path("donate/money/wallet/start/", payviews.wallet_start, name="wallet_start"),
    path("donate/money/wallet/finish/", payviews.wallet_finish, name="wallet_finish"),
]
