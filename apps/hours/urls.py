"""URLs for hours, mounted under each language prefix (paths and names: docs/SITEMAP.md)."""

from django.urls import path

from . import verify, views

app_name = "hours"
urlpatterns = [
    path("hours/", views.mine, name="mine"),
    path("hours/new/", views.new, name="new"),
    path("hours/<int:pk>/withdraw/", views.withdraw, name="withdraw"),
    path("o/<slug:org>/manage/verify/", verify.queue, name="queue"),
    path("o/<slug:org>/manage/verify/<int:pk>/", verify.review, name="review"),
]
