"""URLs for public pages, mounted under each language prefix (paths and names: docs/SITEMAP.md)."""

from django.urls import path
from django.views.generic import TemplateView

from apps.levels import views as levels
from apps.sponsors import views as sponsors

from . import views

app_name = "pages"
urlpatterns = [
    path("", views.home, name="home"),
    path(
        "nonprofits/",
        TemplateView.as_view(template_name="pages/nonprofits.html"),
        name="nonprofits",
    ),
    path(
        "businesses/",
        TemplateView.as_view(template_name="pages/businesses.html"),
        name="businesses",
    ),
    path(
        "privacy/",
        TemplateView.as_view(template_name="pages/privacy.html"),
        name="privacy",
    ),
    path("levels/", levels.ladder, name="levels"),  # the ladder is built in apps/levels (slice C9)
    path("plans/", sponsors.plans, name="plans"),  # the plans are built in apps/sponsors (slice D1)
]
