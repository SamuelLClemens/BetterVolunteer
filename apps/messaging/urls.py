"""URLs of messaging, mounted under each language prefix (paths and names: docs/SITEMAP.md)."""

from django.urls import path

from . import views

app_name = "messaging"
urlpatterns = [
    path("messages/", views.inbox, name="inbox"),
    path("messages/sent/", views.sent, name="sent"),
    path("messages/blocked/", views.blocked, name="blocked"),
    path("messages/blocked/<int:pk>/unblock/", views.unblock, name="unblock"),
    path("messages/<int:pk>/", views.detail, name="detail"),
    path("messages/<int:pk>/report/", views.report, name="report"),
    path("messages/<int:pk>/block/", views.block, name="block"),
    path("u/<slug:handle>/message/", views.compose, name="compose"),
]
