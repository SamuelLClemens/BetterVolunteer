"""Management command: refresh the organisations' calendar feeds (daily) and the public opportunity sources (weekly), withdraw what a source no longer lists and clean up old rows. Does nothing while every switch is off. Runs daily as the Cloud Run job bv-refresh-feeds (docs/OPS.md, Daily jobs)."""

from django.core.management.base import BaseCommand

from apps.external import config, importer


class Command(BaseCommand):
    help = "Refresh each due calendar feed (daily) and public source (weekly), then delete rows expired 30 days ago."

    def add_arguments(self, parser):
        parser.add_argument(
            "--now", action="store_true", help="read every public source now, not only the due ones"
        )

    def handle(self, *args, **options):
        if not config.anything_on():
            self.stdout.write("external feeds are off (data/external_feeds.json)")
            return
        self.stdout.write(str(importer.run_all(force=options["now"])))
