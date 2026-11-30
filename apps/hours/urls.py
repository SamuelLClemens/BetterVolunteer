"""URLs for hours, mounted under each language prefix (paths and names: docs/SITEMAP.md)."""

from django.urls import path

from . import history, mydownload, reportviews, unclaimed, verify, views

app_name = "hours"
urlpatterns = [
    path("hours/", views.mine, name="mine"),
    path("hours/download.csv", mydownload.download, name="download"),
    path("hours/new/", views.new, name="new"),
    path("hours/<int:pk>/", history.detail, name="detail"),
    path("hours/<int:pk>/edit/", history.edit, name="edit"),
    path("hours/<int:pk>/correct/", history.correct, name="correct"),
    path("hours/<int:pk>/withdraw/", views.withdraw, name="withdraw"),
    path("hours/noted/<int:pk>/send/", unclaimed.send, name="send_noted"),
    path("hours/noted/<int:pk>/withdraw/", unclaimed.withdraw, name="withdraw_noted"),
    path("nonprofits/<str:country>/<str:number>/hours/", unclaimed.note, name="self_report"),
    path("o/<slug:org>/manage/verify/report/", reportviews.page, name="report"),
    path("o/<slug:org>/manage/verify/report.csv", reportviews.download, name="report_csv"),
    path("o/<slug:org>/manage/verify/", verify.queue, name="queue"),
    path("o/<slug:org>/manage/verify/<int:pk>/", verify.review, name="review"),
]
