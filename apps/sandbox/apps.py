"""App configuration; with the sandbox setting on, the switch overrides are installed when Django starts."""

from django.apps import AppConfig
from django.conf import settings


class SandboxConfig(AppConfig):
    name = "apps.sandbox"

    def ready(self):
        if getattr(settings, "BV_SANDBOX", False):
            from . import overrides

            overrides.install()
