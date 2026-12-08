"""URLs for public pages, mounted under each language prefix (paths and names: docs/SITEMAP.md)."""

from django.urls import path

from apps.levels import views as levels
from apps.sponsors import views as sponsors

from . import views

app_name = "pages"
urlpatterns = [
    path("", views.home, name="home"),
    path("nonprofits/", views.nonprofits, name="nonprofits"),
    path("businesses/", views.businesses, name="businesses"),
    path("other-opportunities/", views.other_opportunities, name="other_opportunities"),
    path("privacy/", views.privacy, name="privacy"),
    path("about/", views.about, name="about"),
    path("terms/", views.terms, name="terms"),
    # hidden drafts (BV-L1): 404 while data/drafts.json is off
    path("draft/about/", views.draft_about, name="draft_about"),
    path("draft/terms/", views.draft_terms, name="draft_terms"),
    path("draft/privacy/", views.draft_privacy, name="draft_privacy"),
    path("accessibility/", views.accessibility, name="accessibility"),
    path("contact/", views.contact, name="contact"),
    path("contact/thanks/", views.contact_thanks, name="contact_thanks"),
    path("levels/", levels.ladder, name="levels"),  # the ladder is built in apps/levels (slice C9)
    path("plans/", sponsors.plans, name="plans"),  # the plans are built in apps/sponsors (slice D1)
]
