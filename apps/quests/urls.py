"""URLs of quests, the cause passport and the level-up moment, under each language prefix (paths and names: docs/SITEMAP.md)."""

from django.urls import path

from . import views

app_name = "quests"
urlpatterns = [
    path("quests/", views.index, name="index"),
    path("quests/causes/", views.causes, name="causes"),
    path("goals/", views.community_goals, name="goals"),
    path("passport/", views.passport, name="passport"),
    path("level-up/", views.level_up, name="level_up"),
]
