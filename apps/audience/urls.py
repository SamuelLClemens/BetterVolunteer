"""URLs for connections and their named lists (PV1b), mounted under each language prefix (paths and names: docs/SITEMAP.md)."""

from django.urls import path

from . import listviews, views

app_name = "audience"
urlpatterns = [
    path("connections/", views.index, name="connections"),
    path("connections/ask/", views.ask, name="ask"),
    path("connections/<int:pk>/accept/", views.accept, name="accept"),
    path("connections/<int:pk>/decline/", views.decline, name="decline"),
    path("connections/<int:pk>/withdraw/", views.withdraw, name="withdraw"),
    path("connections/<int:pk>/remove/", views.remove, name="remove"),
    path("connections/lists/", listviews.index, name="lists"),
    path("connections/lists/new/", listviews.create, name="list_create"),
    path("connections/lists/<int:pk>/", listviews.detail, name="list"),
    path("connections/lists/<int:pk>/people/", listviews.people, name="list_people"),
    path("connections/lists/<int:pk>/rename/", listviews.rename, name="list_rename"),
    path("connections/lists/<int:pk>/delete/", listviews.delete, name="list_delete"),
]
