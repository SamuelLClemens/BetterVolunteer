"""URL map for sandbox tests: the production map plus the sandbox addresses that config/urls.py adds only under the sandbox settings."""

from django.urls import include, path

from config.urls import *  # noqa: F403
from config.urls import urlpatterns as production

urlpatterns = [path("sandbox/", include("apps.sandbox.urls")), *production]
