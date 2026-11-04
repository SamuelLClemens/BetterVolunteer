"""Root URL map: the health check, the web app manifest and the card-check short links sit outside language prefixes; every page lives under /<language>/ (a /c/<code> link without one is sent to the visitor's language)."""

from django.conf.urls.i18n import i18n_patterns
from django.contrib import admin
from django.urls import include, path

from apps.accounts.urls import allauth_urlpatterns
from apps.core.views import health, manifest
from apps.levels import views as levels

urlpatterns = [
    path("health", health, name="health"),
    path(
        "manifest.webmanifest", manifest, name="manifest"
    ),  # the saved home-screen name and icons: no language prefix
    path(
        "v/", levels.lookup, name="card_check"
    ),  # short links for a card check: no language prefix
    path("v/<str:token>", levels.verify, name="card_verify"),
    path("", include("apps.media.urls")),  # stored images: /images/<key>/, no language prefix
]
urlpatterns += i18n_patterns(
    path("admin/", admin.site.urls),
    path("accounts/", include(allauth_urlpatterns)),
    path("", include("apps.core.urls")),
    path("", include("apps.accounts.urls")),
    path("", include("apps.home.urls")),
    path("", include("apps.pages.urls")),
    path("", include("apps.events.urls")),
    path("", include("apps.orgs.urls")),
    path("", include("apps.hours.urls")),
    path("", include("apps.checkin.urls")),
    path("", include("apps.levels.urls")),
    path("", include("apps.profiles.urls")),
    path("", include("apps.ratings.urls")),
    path("", include("apps.rewards.urls")),
    path("", include("apps.sponsors.urls")),
    path("", include("apps.social.urls")),
    path("", include("apps.notify.urls")),
    path("", include("apps.safety.urls")),
    path("", include("apps.waitlist.urls")),
)
