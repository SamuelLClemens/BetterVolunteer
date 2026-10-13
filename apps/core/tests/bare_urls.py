"""Navigation test URL map with only the landing and audience pages, for checking that the phone bar needs two items."""

from django.conf.urls.i18n import i18n_patterns
from django.urls import include, path

urlpatterns = i18n_patterns(path("", include("apps.pages.urls")))
