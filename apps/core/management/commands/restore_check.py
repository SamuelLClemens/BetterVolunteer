"""manage.py restore_check FILE: the restore drill on any dump, a local file or a gs:// object, in an empty scratch database."""

import tempfile

from django.core.management.base import BaseCommand, CommandError

from apps.core import backup


class Command(BaseCommand):
    help = "Restore a dump into an empty scratch database and compare row counts with the file; fails on any difference."

    def add_arguments(self, parser):
        parser.add_argument("source", help="path to a .json.gz dump, or gs://bucket/path")

    def handle(self, *args, source, **options):
        with tempfile.TemporaryDirectory() as work:
            dump = backup.fetch(source, work)
            if not dump.exists():
                raise CommandError(f"{source} does not exist.")
            bad = backup.restore_check(dump)
            rows = backup.row_counts(dump)
        if bad:
            detail = ", ".join(f"{m} file {a} restored {b}" for m, (a, b) in bad.items())
            raise CommandError(f"Restore check failed: {detail}")
        self.stdout.write(
            f"restore ok: {len(rows)} models, {sum(rows.values())} rows restored and counted"
        )
