"""URLs for the contributions profile, mounted under each language prefix (paths and names: docs/SITEMAP.md)."""

from django.urls import path

from . import views

app_name = "profiles"
urlpatterns = [
    path("profile/", views.me, name="me"),
    path("profile/visibility/", views.visibility, name="visibility"),
    path("profile/skills/", views.skills, name="skills"),
    path("profile/photo/", views.picture, {"kind": "photo"}, name="photo"),
    path("profile/banner/", views.picture, {"kind": "banner"}, name="banner"),
    path("profile/photo/remove/", views.remove_picture, {"kind": "photo"}, name="photo_remove"),
    path("profile/banner/remove/", views.remove_picture, {"kind": "banner"}, name="banner_remove"),
    path("u/<slug:handle>/", views.detail, name="detail"),
]
