"""URLs for the volunteer lists and waiting lists, mounted under each language prefix (paths and names: docs/SITEMAP.md)."""

from django.urls import path

from . import demandviews, embedviews, views, waitviews

app_name = "volunteers"
urlpatterns = [
    path("o/<slug:org>/manage/volunteers/", views.listing, name="list"),
    path("o/<slug:org>/manage/volunteers/export.csv", views.export, name="csv"),
    path("o/<slug:org>/manage/volunteers/<int:user_id>/", views.detail, name="detail"),
    path("opportunities/<int:pk>/wait/", waitviews.wait, name="wait"),
    path("opportunities/<int:pk>/unwait/", waitviews.unwait, name="unwait"),
    path("opportunities/<int:pk>/cannot-come/<str:token>/", waitviews.cannot, name="cannot"),
    path("o/<slug:org>/widget/", embedviews.widget, name="embed_widget"),
    path("o/<slug:org>/badge/", embedviews.badge, name="embed_badge"),
    path("o/<slug:org>/manage/widget/", embedviews.snippet, name="snippet"),
    path("o/<slug:org>/manage/volunteers/demand/", demandviews.page, name="demand"),
]
