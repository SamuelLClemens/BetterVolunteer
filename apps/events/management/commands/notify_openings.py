"""Management command: tell members when volunteer days open where they live (L9). Safe to run more than once a day; the go-live session schedules it daily."""

from django.core.management.base import BaseCommand

from apps.events import openings


class Command(BaseCommand):
    help = (
        "Tell members who joined with a city or country, once, that volunteer days are open there."
    )

    def handle(self, *args, **options):
        self.stdout.write(f"{openings.notify()} notices")
