"""Sandbox addresses (no language prefix), included by config/urls.py only while the sandbox setting is on."""

from django.urls import path

from . import views

app_name = "sandbox"
urlpatterns = [
    path("", views.index, name="index"),
    path("in/", views.sign_in, name="sign_in"),
    path("link/<str:token>/", views.link, name="link"),
    path("out/", views.sign_out, name="sign_out"),
    path("outbox/", views.outbox, name="outbox"),
    path("clock/", views.clock_page, name="clock"),
    path("reset/", views.reset, name="reset"),
]
