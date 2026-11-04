"""App registration for safety: the data export, the clean-up of free text when an item's account is deleted, and the two notice kinds (slice E3a)."""

from django.apps import AppConfig


class SafetyConfig(AppConfig):
    name = "apps.safety"

    def ready(self):
        from . import export, notices, signals  # noqa: F401  (register the exporter, the clean-up and the notice kinds)
