"""App configuration for near-me search (slice N1): keeps each nonprofit's city point current when its page is saved."""

from django.apps import AppConfig


class NearmeConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.nearme"

    def ready(self):
        from . import signals  # noqa: F401  (connects the city point to saving an organization)
        from .find import saved  # noqa: F401  (registers the saved searches in "Download my data")
