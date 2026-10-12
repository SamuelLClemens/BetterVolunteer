"""URLs for public pages, mounted under each language prefix."""

from django.urls import path

from . import views

app_name = "pages"
urlpatterns = [path("", views.home, name="home")]
