"""App registration for after-good socials (slice SO3): the member's replies in "Download my data". Every part is OFF: data/socials.json."""

from django.apps import AppConfig


class SocialsConfig(AppConfig):
    name = "apps.socials"

    def ready(self):
        from . import export  # noqa: F401, PLC0415  (the member's replies in "Download my data")
