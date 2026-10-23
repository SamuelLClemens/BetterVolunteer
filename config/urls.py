"""Root URL map: the health check sits outside language prefixes; every page lives under /<language>/ (a /c/<code> link without one is sent to the visitor's language)."""

from django.conf.urls.i18n import i18n_patterns
from django.contrib import admin
from django.urls import include, path

from apps.accounts.urls import allauth_urlpatterns
from apps.core.views import health

urlpatterns = [path("health", health, name="health")]
urlpatterns += i18n_patterns(
    path("admin/", admin.site.urls),
    path("accounts/", include(allauth_urlpatterns)),
    path("", include("apps.accounts.urls")),
    path("", include("apps.home.urls")),
    path("", include("apps.pages.urls")),
    path("", include("apps.events.urls")),
    path("", include("apps.orgs.urls")),
    path("", include("apps.hours.urls")),
    path("", include("apps.checkin.urls")),
)
