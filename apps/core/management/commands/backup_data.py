"""manage.py backup_data: dump everything people entered, prove it restores, then copy it to a folder or a private bucket."""

import os
import tempfile

from django.core.management.base import BaseCommand, CommandError

from apps.core import backup


class Command(BaseCommand):
    help = "Write a compressed dump and manifest, restore it into a scratch database to prove it, and deliver it."

    def add_arguments(self, parser):
        bucket = os.environ.get("BV_BACKUP_BUCKET", "")
        parser.add_argument(
            "--to",
            default=f"gs://{bucket}" if bucket else "",
            help="a folder or gs://bucket[/prefix] (default: gs://$BV_BACKUP_BUCKET)",
        )
        parser.add_argument(
            "--label",
            default="daily",
            help="part of the file name and folder, for example pre-migrate",
        )
        parser.add_argument(
            "--skip-restore-check", action="store_true", help="deliver without the scratch restore"
        )

    def handle(self, *args, to, label, skip_restore_check, **options):
        if not to:
            raise CommandError("No destination: pass --to or set BV_BACKUP_BUCKET.")
        target = f"{to.rstrip('/')}/{label}" if to.startswith("gs://") else to
        with tempfile.TemporaryDirectory() as work:
            dump, manifest = backup.write_dump(work, label)
            rows = backup.row_counts(dump)
            if not skip_restore_check:
                bad = backup.restore_check(dump)
                if bad:
                    detail = ", ".join(f"{m} file {a} restored {b}" for m, (a, b) in bad.items())
                    raise CommandError(f"Restore check failed, nothing delivered: {detail}")
            delivered = backup.deliver([dump, manifest], target)
        self.stdout.write(
            f"backup ok: {len(rows)} models, {sum(rows.values())} rows, "
            f"restore {'skipped' if skip_restore_check else 'proven'}, delivered {', '.join(delivered)}"
        )
