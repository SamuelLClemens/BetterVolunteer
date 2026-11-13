"""URLs for near-me search, mounted under each language prefix (paths and names: docs/SITEMAP.md)."""

from django.urls import path

from . import views
from .find import views as find

app_name = "nearme"
urlpatterns = [
    path("near-me/", views.search, name="search"),
    path("find/", find.index, name="find"),
    path("find/save/", find.save, name="find_save"),
    path("find/searches/", find.searches, name="find_mine"),
    path("find/s/<str:token>/", find.open_saved, name="find_open"),
    path("find/s/<str:token>/stop/", find.stop, name="find_stop"),
    path("o/<slug:org>/manage/causes/", views.causes, name="causes"),
]
