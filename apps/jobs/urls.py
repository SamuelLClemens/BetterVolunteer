"""URLs of job openings, mounted under each language prefix (paths and names: docs/SITEMAP.md)."""

from django.urls import path

from . import views

app_name = "jobs"
urlpatterns = [
    path("jobs/", views.listing, name="list"),
    path("jobs/<int:pk>/", views.detail, name="detail"),
    path("jobs/<int:pk>/report/", views.report, name="report"),
    path("o/<slug:org>/manage/jobs/", views.manage, name="manage"),
    path("o/<slug:org>/manage/jobs/new/", views.edit, name="new"),
    path("o/<slug:org>/manage/jobs/<int:pk>/", views.edit, name="edit"),
    path("o/<slug:org>/manage/jobs/<int:pk>/close/", views.close, name="close"),
]
