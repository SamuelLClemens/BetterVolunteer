"""Invite the shortlisted nonprofits of launch metros to claim their page (slice SU1): once, at the public contact address their own site published, within the caps, and only while `enabled` in data/supply.json is true. `--dry-run` lists nothing private and sends nothing."""

from django.conf import settings
from django.core.management.base import BaseCommand

from apps.messaging import outreach
from apps.orgs import supply


class Command(BaseCommand):
    help = __doc__

    def add_arguments(self, parser):
        parser.add_argument(
            "--metro",
            action="append",
            default=[],
            help="a metro id of data/metros.json (repeatable)",
        )
        parser.add_argument(
            "--limit", type=int, default=None, help="try at most this many nonprofits"
        )
        parser.add_argument("--dry-run", action="store_true", help="send and write nothing")

    def handle(self, *args, metro, limit, dry_run, **options):
        chosen = metro
        if not chosen:
            confirmed = supply.settings().launch_metros
            scope = (settings.BV_COUNTRY,) if settings.BV_COUNTRY else tuple(confirmed)
            chosen = [m for country in scope for m in confirmed.get(country, ())]
        if not chosen:
            self.stdout.write(
                "no launch metro confirmed in data/supply.json: name one with --metro"
            )
            return
        result = outreach.run(chosen, limit=limit, dry_run=dry_run)
        if result.get("off"):
            self.stdout.write("outreach is off (data/supply.json enabled is false): nothing sent")
            return
        self.stdout.write(
            ("dry run: " if dry_run else "invitations: ")
            + (
                ", ".join(f"{k} {v}" for k, v in sorted(result.items()))
                or "nobody on the shortlist"
            )
        )
