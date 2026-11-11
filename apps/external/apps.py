"""App configuration for days listed from organisations' own calendars (slice R1b)."""

from django.apps import AppConfig


class ExternalConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.external"
