"""App configuration for the benefit engine (slices G4a, G5 and G6): offer inventory, allocation, the append-only ledger and the Community Pool, OFF behind data/benefits.json."""

from django.apps import AppConfig


class BenefitsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.benefits"

    def ready(self):
        from . import export  # noqa: F401  (registers the member's units in "Download my data")
