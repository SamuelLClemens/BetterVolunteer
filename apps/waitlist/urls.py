"""URLs for the waiting list, mounted under each language prefix (paths and names: docs/SITEMAP.md)."""

from django.urls import path

from . import views

app_name = "waitlist"
urlpatterns = [
    path("waitlist/", views.join, name="join"),
    path("waitlist/partner/", views.partner, name="partner"),
    path("waitlist/thanks/", views.thanks, name="thanks"),
    path("waitlist/confirm/<str:token>/", views.confirm, name="confirm"),
    path("waitlist/invited/<str:token>/", views.invited, name="invited"),
    path("waitlist/remove/", views.remove, name="remove"),
    path("waitlist/removed/", views.removed, name="removed"),
]
