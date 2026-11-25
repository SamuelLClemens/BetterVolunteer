"""Management command: tell members when volunteer days open where they live (L9). Safe to run more than once a day; the go-live session schedules it daily."""

from django.core.management.base import BaseCommand

from apps.crews import config as crews
from apps.crews import holds
from apps.events import openings
from apps.nearme.find import digest


class Command(BaseCommand):
    help = (
        "Tell members who joined with a city or country, once, that volunteer days are open there."
    )

    def handle(self, *args, **options):
        self.stdout.write(f"{openings.notify()} notices")
        self.stdout.write(
            f"{digest.send_due()} find digests"
        )  # FD1: saved searches ride on this daily job
        if (
            crews.any_enabled()
        ):  # SO1: places held for crews and buddies whose time has passed lapse here too
            self.stdout.write(f"{holds.lapse_due()} held places lapsed")
