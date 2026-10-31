"""App registration for hours: logged volunteer hours, the verification queue and the audit trail (slice C6); it registers its data export, and hears when a nonprofit is approved and sends the notes waiting for it (H1)."""

from django.apps import AppConfig


class HoursConfig(AppConfig):
    name = "apps.hours"

    def ready(self):
        from apps.orgs import services as orgs

        from . import export, selfreport  # noqa: F401  (importing export registers "Download my data")

        orgs.approved.connect(selfreport.on_approved, dispatch_uid="hours_send_noted_hours")
