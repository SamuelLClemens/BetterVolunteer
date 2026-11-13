"""App configuration for job openings at nonprofits (slice J1)."""

from django.apps import AppConfig


class JobsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.jobs"

    def ready(self):
        from . import export  # noqa: F401  (adds the member's reports to "Download my data")
