"""manage.py restore_drill: restore the newest backup into an empty drill database (a Cloud Run job, SR2) and report counts, seconds and the copy's age."""

import json
import os
import tempfile

from django.core.management.base import BaseCommand, CommandError

from apps.core import drill


class Command(BaseCommand):
    help = "Restore the newest bucket copy into the empty drill database, compare rows with its manifest, then drop everything. Prints counts only."

    def add_arguments(self, parser):
        parser.add_argument(
            "--bucket",
            default=os.environ.get("BV_BACKUP_BUCKET", ""),
            help="backup bucket name (default $BV_BACKUP_BUCKET)",
        )
        parser.add_argument(
            "--max-age-hours",
            type=float,
            default=7,
            help="fail when the newest copy is older (the backup runs every 6 hours); 0 turns the check off",
        )

    def handle(self, *args, bucket, max_age_hours, **options):
        if not bucket:
            raise CommandError("No bucket: pass --bucket or set BV_BACKUP_BUCKET.")
        try:
            with tempfile.TemporaryDirectory() as work:
                dump, manifest, source, age = drill.fetch_newest(bucket, work)
                report = drill.run(dump, manifest, age, int(max_age_hours * 60))
        except drill.DrillRefused as refusal:
            raise CommandError(f"Restore drill failed: {refusal}") from refusal
        self.stdout.write(json.dumps({**report, "copy": source}))
