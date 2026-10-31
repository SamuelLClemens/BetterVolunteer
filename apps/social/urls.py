"""URLs for the community pages, mounted under each language prefix (paths and names: docs/SITEMAP.md)."""

from django.urls import path

from . import views

app_name = "social"
urlpatterns = [
    path("people/", views.people, name="people"),
    path("people/optin/", views.optin, name="optin"),
    path("people/<slug:code>/follow/", views.follow, name="follow"),
    path("people/<slug:code>/unfollow/", views.unfollow, name="unfollow"),
    path("people/<slug:code>/hide/", views.hide, name="hide"),
    path("people/<slug:code>/unhide/", views.unhide, name="unhide"),
    path("invite/<slug:code>/", views.invite_landing, name="invite"),
]
