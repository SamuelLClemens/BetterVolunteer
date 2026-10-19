"""URLs for organizations, mounted under each language prefix (paths and names: docs/SITEMAP.md)."""

from django.urls import path

from . import team, views

app_name = "orgs"
urlpatterns = [
    path("o/new/", views.new, name="new"),
    path("o/<slug:org>/", views.page, name="page"),
    path("o/<slug:org>/manage/", views.dashboard, name="dashboard"),
    path("o/<slug:org>/manage/team/", team.team, name="team"),
    path("o/<slug:org>/manage/page/", views.edit, name="edit"),
    path("invitations/<int:pk>/", team.invitation, name="invitation"),
]
