"""Root URL map: the health check sits outside language prefixes; every page lives under /<language>/."""

from django.conf.urls.i18n import i18n_patterns
from django.contrib import admin
from django.urls import include, path

from apps.core.views import healthz

urlpatterns = [path("healthz", healthz, name="healthz")]
urlpatterns += i18n_patterns(
    path("admin/", admin.site.urls),
    path("", include("apps.pages.urls")),
    path("", include("apps.events.urls")),
)
