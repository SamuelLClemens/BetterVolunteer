"""URLs of Get help (slice NP3), mounted under each language prefix (paths and names: docs/SITEMAP.md): the public search and a nonprofit team's pages for its services."""

from django.urls import path

from . import manageviews, views

app_name = "gethelp"
urlpatterns = [
    path("get-help/", views.search_page, name="search"),
    path("o/<slug:org>/manage/help/", manageviews.index, name="manage"),
    path("o/<slug:org>/manage/help/new/", manageviews.new, name="new"),
    path("o/<slug:org>/manage/help/<int:pk>/", manageviews.edit, name="edit"),
    path("o/<slug:org>/manage/help/<int:pk>/remove/", manageviews.remove, name="remove"),
]
