"""URLs of the giving pledges (slice BZ4), mounted under each language prefix (paths and names: docs/SITEMAP.md)."""

from django.urls import path

from . import views

app_name = "giving"
urlpatterns = [
    path("o/<slug:org>/manage/giving/", views.overview, name="manage"),
    path("o/<slug:org>/manage/giving/new/", views.edit, name="new"),
    path("o/<slug:org>/manage/giving/<int:pk>/", views.edit, name="edit"),
    path("o/<slug:org>/manage/giving/<int:pk>/submit/", views.submit, name="submit"),
    path("o/<slug:org>/manage/giving/<int:pk>/withdraw/", views.withdraw, name="withdraw"),
]
