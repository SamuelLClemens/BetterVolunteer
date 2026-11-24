"""App configuration for the benefit engine (slices G4a and G5): offer inventory, allocation and the append-only ledger, OFF behind data/benefits.json."""

from django.apps import AppConfig


class BenefitsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.benefits"

    def ready(self):
        from . import export  # noqa: F401  (registers the member's units in "Download my data")
