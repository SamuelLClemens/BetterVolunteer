"""URLs of the business page feature (slice BZ1), mounted under each language prefix (paths and names: docs/SITEMAP.md): the directory, the team's logo and banner page and the window sticker."""

from django.urls import path

from . import views

app_name = "bizpage"
urlpatterns = [
    path("give-back/", views.give_back, name="directory"),
    path("o/<slug:org>/manage/look/", views.look, name="look"),
    path("o/<slug:org>/manage/sticker/", views.window, name="sticker"),
]
