"""App registration for orgs: nonprofits and businesses, their roles and admin approval (slice C2), and who may fetch a nonprofit's imported pictures (R3)."""

from django.apps import AppConfig


class OrgsConfig(AppConfig):
    name = "apps.orgs"

    def ready(self):
        from apps.media import visibility  # noqa: PLC0415  (models must be loaded first)

        from . import signals  # noqa: F401  (connects the account-deletion hand-over)
        from .enrich import pictures  # noqa: PLC0415

        for (
            kind
        ) in pictures.KINDS:  # a nonprofit's logo and cover are public wherever its page shows them
            visibility.register(kind, pictures.can_fetch)
