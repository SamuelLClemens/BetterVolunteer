"""URLs for volunteer days, mounted under each language prefix (paths and names: docs/SITEMAP.md)."""

from django.urls import path

from . import messageview, organizer, views

app_name = "events"
urlpatterns = [
    path("opportunities/", views.opportunities, name="list"),
    path("opportunities/<int:pk>/", views.detail, name="detail"),
    path("opportunities/<int:pk>/join/", views.join, name="join"),
    path("opportunities/<int:pk>/leave/", views.leave, name="leave"),
    path("opportunities/<int:pk>/day.ics", views.ics_file, name="ics"),
    path("calendar/", views.calendar, name="calendar"),
    path("o/<slug:org>/manage/days/", organizer.days, name="manage"),
    path("o/<slug:org>/manage/days/new/", organizer.new, name="new"),
    path("o/<slug:org>/manage/days/<int:pk>/", organizer.edit, name="edit"),
    path("o/<slug:org>/manage/days/<int:pk>/message/", messageview.write, name="message"),
    path("o/<slug:org>/manage/days/<int:pk>/cancel/", organizer.cancel, name="cancel"),
]
