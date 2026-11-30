"""URLs of event proposals, mounted under each language prefix (paths and names: docs/SITEMAP.md)."""

from django.urls import path

from . import views

app_name = "proposals"
urlpatterns = [
    path("propose/", views.propose, name="propose"),
    path("propose/mine/", views.mine, name="mine"),
    path("propose/<int:pk>/withdraw/", views.withdraw, name="withdraw"),
    path("o/<slug:org>/manage/proposals/", views.queue, name="queue"),
    path("o/<slug:org>/manage/proposals/<int:pk>/decide/", views.decide, name="decide"),
    path("opportunities/<int:pk>/accept-risk/", views.accept_risk, name="accept_risk"),
    path("opportunities/<int:pk>/report/", views.report, name="report"),
]
