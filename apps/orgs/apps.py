"""App registration for orgs: nonprofits and businesses, their roles and admin approval (slice C2)."""

from django.apps import AppConfig


class OrgsConfig(AppConfig):
    name = "apps.orgs"

    def ready(self):
        from . import signals  # noqa: F401  (connects the account-deletion hand-over)
