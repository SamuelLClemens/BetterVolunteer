"""App registration for professional: the professional side of the profile and the record link (slice G11)."""

from django.apps import AppConfig


class ProfessionalConfig(AppConfig):
    name = "apps.professional"

    def ready(self):
        from . import export  # noqa: F401  (registers the account export)
