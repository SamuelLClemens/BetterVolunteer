"""Management command: clear the location results of settled check-ins older than the retention period (BV2-7). Not scheduled until the owner decides the period; safe to run more than once a day."""

from django.core.management.base import BaseCommand

from apps.checkin import purge


class Command(BaseCommand):
    help = "Clear the stored location results (distance, accuracy, inside or outside, reading counts) of settled check-ins past the retention period."

    def handle(self, *args, **options):
        self.stdout.write(f"{purge.purge()} check-ins had their location results cleared")
