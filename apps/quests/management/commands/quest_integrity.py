"""manage.py quest_integrity [--days 90]: the share of verified hours that sit on a day above the daily cap, against the target in data/quests.json. Prints counts only, never a name."""

from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.quests import integrity


class Command(BaseCommand):
    help = "Print the share of verified hours on a day above the daily cap, against the target."

    def add_arguments(self, parser):
        parser.add_argument("--days", type=int, default=90, help="how many days back (default 90)")

    def handle(self, *args, **options):
        since = timezone.localdate() - timedelta(days=options["days"])
        result = integrity.report(since)
        verdict = "within" if result.within_target else "OVER"
        self.stdout.write(
            f"Verified hours since {since}: {result.total_minutes / 60:.1f} h. "
            f"On flagged days: {result.flagged_minutes / 60:.1f} h "
            f"({result.flagged_days} person-days, {result.people} people). "
            f"Share {result.percent:.2f}%: {verdict} the target of under {result.target_percent}%."
        )
