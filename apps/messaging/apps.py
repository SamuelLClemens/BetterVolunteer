"""App configuration for messages between members (slice M2; OFF: data/messaging.json)."""

from django.apps import AppConfig


class MessagingConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.messaging"

    def ready(self):
        from . import export, queue  # noqa: F401  (the data export; release on approval)
