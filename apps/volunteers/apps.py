"""App configuration for the volunteer lists and the waiting lists of nonprofits (slice NP2)."""

from django.apps import AppConfig


class VolunteersConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.volunteers"

    def ready(self):
        from . import export, kinds  # noqa: F401  (registers the notice kinds; adds a member's waiting lists to "Download my data")
