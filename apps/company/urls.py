"""URLs of company volunteering (slice BZ2), mounted under each language prefix (paths and names: docs/SITEMAP.md): a colleague's join, confirm and own pages, the business team's page and CSV, and a nonprofit's team days."""

from django.urls import path

from . import dayviews, joinviews, manageviews

app_name = "company"
urlpatterns = [
    path("o/<slug:org>/join/", joinviews.join, name="join"),
    path("o/<slug:org>/join/<str:token>/", joinviews.confirm, name="confirm"),
    path("o/<slug:org>/company/", joinviews.mine, name="mine"),
    path("o/<slug:org>/manage/company/", manageviews.page, name="manage"),
    path("o/<slug:org>/manage/company/report.csv", manageviews.report_csv, name="report_csv"),
    path("o/<slug:org>/manage/team-days/", dayviews.inbox, name="team_days"),
]
