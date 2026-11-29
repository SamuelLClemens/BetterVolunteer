"""URLs of the journal (slice JR1), mounted under each language prefix (paths and names: docs/SITEMAP.md)."""

from django.urls import path

from . import views

app_name = "memories"
urlpatterns = [
    path("memories/", views.entries, name="list"),
    path("memories/new/", views.new, name="new"),
    path("memories/<int:pk>/", views.detail, name="detail"),
    path("memories/<int:pk>/edit/", views.edit, name="edit"),
    path("memories/<int:pk>/delete/", views.delete, name="delete"),
    path("memories/<int:pk>/photos/", views.photo_add, name="photo_add"),
    path("memories/<int:pk>/photos/<int:photo>/remove/", views.photo_remove, name="photo_remove"),
    path("memories/<int:pk>/share/", views.share, name="share"),
    path("memories/<int:pk>/report/", views.report, name="report"),
]
