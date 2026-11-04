"""URLs for report and hide, mounted under each language prefix (paths and names: docs/SITEMAP.md). Hiding is done in the admin and has no page here."""

from django.urls import path

from . import views

app_name = "safety"
urlpatterns = [
    path("u/<slug:handle>/report/", views.report_profile, name="report_profile"),
    path("report/image/<str:key>/", views.report_image, name="report_image"),
    path("report/thanks/", views.thanks, name="thanks"),
]
