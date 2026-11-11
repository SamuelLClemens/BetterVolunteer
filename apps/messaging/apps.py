"""App configuration for messages between members (slice M2; OFF: data/messaging.json)."""

from django.apps import AppConfig


class MessagingConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.messaging"

    def ready(self):
        from . import export  # noqa: F401  (registers the data export)
