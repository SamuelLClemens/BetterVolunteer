"""URLs of messaging, mounted under each language prefix (paths and names: docs/SITEMAP.md)."""

from django.urls import path

from . import staff, views, views_thread

app_name = "messaging"
urlpatterns = [
    path("messages/", views.inbox, name="inbox"),
    path("messages/sent/", views.sent, name="sent"),
    path("messages/blocked/", views.blocked, name="blocked"),
    path("messages/blocked/<int:pk>/unblock/", views.unblock, name="unblock"),
    path("messages/with/<slug:handle>/", views_thread.conversation, name="conversation"),
    path("messages/<int:pk>/", views.detail, name="detail"),
    path("messages/<int:pk>/report/", views.report, name="report"),
    path("messages/<int:pk>/block/", views.block, name="block"),
    path("messages/staff/", staff.queue, name="staff"),
    path("messages/staff/report/<int:pk>/hide/", staff.hide_sending, name="staff_hide"),
    path("messages/staff/report/<int:pk>/review/", staff.review_report, name="staff_review"),
    path("messages/staff/member/<int:pk>/show/", staff.show_sending, name="staff_show"),
    path("u/<slug:handle>/block/", views.block_profile, name="block_profile"),
    path("u/<slug:handle>/message/", views.compose, name="compose"),
    path("o/<slug:org>/message/", views.compose_org, name="compose_org"),
    path(
        "nonprofits/<str:country>/<str:number>/message/",
        views.compose_nonprofit,
        name="compose_nonprofit",
    ),
]
