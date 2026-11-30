"""URLs for the contributions profile, mounted under each language prefix (paths and names: docs/SITEMAP.md)."""

from django.urls import path

from . import avatarviews, cardviews, editviews, impactviews, lookviews, views

app_name = "profiles"
urlpatterns = [
    path("profile/", views.me, name="me"),
    path("profile/visibility/", views.visibility, name="visibility"),
    path("profile/edit/", editviews.edit, name="edit"),
    path("profile/part/", editviews.part, name="part"),
    path("profile/every-part/", editviews.every_part, name="every_part"),
    path("profile/setup/", editviews.setup, name="setup"),
    path("profile/avatar/", avatarviews.page, name="avatar"),
    path("profile/avatar/save/", avatarviews.save, name="avatar_save"),
    path("profile/look/", lookviews.page, name="look"),
    path("profile/look/save/", lookviews.save, name="look_save"),
    path("settings/privacy/", editviews.privacy, name="privacy"),
    path("profile/skills/", views.skills, name="skills"),
    path("profile/photo/", views.picture, {"kind": "photo"}, name="photo"),
    path("profile/banner/", views.picture, {"kind": "banner"}, name="banner"),
    path("profile/photo/remove/", views.remove_picture, {"kind": "photo"}, name="photo_remove"),
    path("profile/banner/remove/", views.remove_picture, {"kind": "banner"}, name="banner_remove"),
    path("profile/impact/", impactviews.index, name="impact"),
    path("profile/impact/year/", impactviews.year, name="year"),
    path("profile/impact/year/<int:year>/", impactviews.year, name="year_of"),
    path("u/<slug:handle>/", views.detail, name="detail"),
    path("u/<slug:handle>/card.png", cardviews.image, name="card"),
]
