"""URLs for check-in, mounted under each language prefix (paths and names: docs/SITEMAP.md); /c/<token> also works without the prefix."""

from django.urls import path

from . import kiosk, organizer, sheet, views

app_name = "checkin"
urlpatterns = [
    path("opportunities/<int:pk>/check-in/", views.check_in, name="in"),
    path("opportunities/<int:pk>/check-out/", views.check_out, name="out"),
    path("opportunities/<int:pk>/location/", views.consent_screen, name="consent"),
    path("opportunities/<int:pk>/reading/", views.position_reading, name="reading"),
    path("c/<str:token>", views.qr, name="qr"),
    path("o/<slug:org>/manage/days/<int:pk>/code/", organizer.code, name="code"),
    path("o/<slug:org>/manage/days/<int:pk>/sheet/", sheet.sheet, name="sheet"),
    path("o/<slug:org>/manage/days/<int:pk>/sheet/enter/", sheet.enter, name="sheet_enter"),
    path("o/<slug:org>/manage/days/<int:pk>/kiosk/", kiosk.screen, name="kiosk"),
    path("o/<slug:org>/manage/days/<int:pk>/kiosk/leave/", kiosk.leave, name="kiosk_leave"),
]
