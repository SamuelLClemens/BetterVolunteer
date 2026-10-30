"""Navigation test URL map with only the landing and audience pages, for checking that the phone bar needs two items."""

from django.conf.urls.i18n import i18n_patterns
from django.urls import include, path

from apps.core.views import manifest

# The page head links the manifest, so every URL map that renders a page needs it.
urlpatterns = [path("manifest.webmanifest", manifest, name="manifest")]
urlpatterns += i18n_patterns(path("", include("apps.pages.urls")))
