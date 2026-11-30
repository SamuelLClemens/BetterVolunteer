"""URLs for the team's inbox of requests, mounted under each language prefix (paths and names: docs/SITEMAP.md)."""

from django.urls import path

from . import views

app_name = "responses"
urlpatterns = [
    path("o/<slug:org>/manage/inbox/", views.inbox, name="inbox"),
    path("o/<slug:org>/manage/inbox/<int:pk>/seen/", views.seen, name="seen"),
]
