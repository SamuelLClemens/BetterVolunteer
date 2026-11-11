"""Management command: refresh the organisations' calendar feeds and clean up old rows (R1b). Does nothing while the switch is off. The go-live session schedules it daily (apps/external/NOTES.md)."""

from django.core.management.base import BaseCommand

from apps.external import config, importer


class Command(BaseCommand):
    help = "Refresh each due calendar feed (one request each) and delete rows expired 30 days ago."

    def handle(self, *args, **options):
        if not config.anything_on():
            self.stdout.write("external feeds are off (data/external_feeds.json)")
            return
        self.stdout.write(str(importer.run_all()))
