"""App registration for social: people you may have met, following and invite a friend (slice C12)."""

from django.apps import AppConfig


class SocialConfig(AppConfig):
    name = "apps.social"

    def ready(self):
        from . import signals  # noqa: F401  (connects the sign-up receiver)
