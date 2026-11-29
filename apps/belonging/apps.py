"""App registration for recaps, kudos, day chat, follows and the calm list (slice SO2): the receiver that makes a recap when a check-out is saved, and the member's data in "Download my data". Every part is OFF: data/belonging.json."""

from django.apps import AppConfig


class BelongingConfig(AppConfig):
    name = "apps.belonging"

    def ready(self):
        from . import (  # noqa: F401, PLC0415  (the check-out receiver; the member's data in "Download my data")
            export,
            signals,
        )
