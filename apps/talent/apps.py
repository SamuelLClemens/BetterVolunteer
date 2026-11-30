"""App registration for talent: talent search for employers and nonprofits (slice TL1)."""

from django.apps import AppConfig


class TalentConfig(AppConfig):
    name = "apps.talent"

    def ready(self):
        from . import export  # noqa: F401  (registers the account export)
