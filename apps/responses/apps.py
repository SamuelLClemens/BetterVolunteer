"""App configuration for response accountability (slice N1)."""

from django.apps import AppConfig


class ResponsesConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.responses"

    def ready(self):
        from . import export, kinds, signals  # noqa: F401  (registers the notice kind, the signals and "Download my data")
