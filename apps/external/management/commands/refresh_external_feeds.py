"""Management command: refresh the organisations' calendar feeds (daily) and the public opportunity sources (weekly), withdraw what a source no longer lists and clean up old rows. Does nothing while every switch is off. Runs daily as the Cloud Run job bv-refresh-feeds (docs/OPS.md, Daily jobs)."""

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from apps.external import config, importer, providers


class Command(BaseCommand):
    help = "Refresh each due calendar feed (daily) and public source (weekly), then delete rows expired 30 days ago."

    def add_arguments(self, parser):
        self.add_arguments_dry_run(parser)
        parser.add_argument(
            "--now", action="store_true", help="read every public source now, not only the due ones"
        )

    def add_arguments_dry_run(self, parser):
        parser.add_argument(
            "--dry-run",
            metavar="SOURCE",
            help="read one source now and print its counts and the first titles; writes nothing and ignores its switch (OF1)",
        )

    def handle(self, *args, **options):
        if options.get("dry_run"):
            return self.dry_run(options["dry_run"])
        if not config.anything_on():
            self.stdout.write("external feeds are off (data/external_feeds.json)")
            return
        self.stdout.write(str(importer.run_all(force=options["now"])))

    def dry_run(self, name):
        provider = providers.get(name)
        if provider is None:
            raise CommandError(f"unknown source {name!r}; known: {', '.join(providers.PROVIDERS)}")
        result = provider.fetch_days(timezone.now(), config.settings())
        self.stdout.write(
            f"{name}: {len(result.days)} days, dropped {dict(result.dropped)}, truncated {result.truncated}; nothing written"
        )
        for day in result.days[:3]:
            self.stdout.write(f"  {day.local_date} {day.title}")
