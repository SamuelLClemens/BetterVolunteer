"""Print the metro report (slice SU1): per country and metro, the supply and demand counts, the gate's "ready" or "not yet" and the two proposed metros. Counts only; a count of people under the floor prints as "fewer than 10". Read-only: it changes nothing and sends nothing."""

from django.core.management.base import BaseCommand

from apps.waitlist import metro_report

HEAD = f"{'#':>2} {'metro':<24}{'approved':>9}{'pending':>8}{'pages':>6}{'waiting':>14}{'members':>14}{'opps30':>7}{'orgs':>5}  gate"


class Command(BaseCommand):
    help = __doc__

    def add_arguments(self, parser):
        parser.add_argument("--country", choices=["US", "IL"], help="one country only")

    def handle(self, *args, country, **options):
        for code in [country] if country else metro_report.countries():
            self.stdout.write(f"\n{code}\n{HEAD}")
            for row in metro_report.report(code):
                gate = row.status.label if row.status else ""
                if row.status and not row.status.ready:
                    gate += " (" + "; ".join(row.status.reasons) + ")"
                mark = "*" if row.proposed else ("+" if row.confirmed else " ")
                self.stdout.write(
                    f"{row.rank or '':>2} {row.name:<24}{row.approved:>9}{row.pending:>8}{row.enriched:>6}"
                    f"{row.waiting_text:>14}{row.members_text:>14}{row.opportunities:>7}{row.nonprofits:>5}  {mark} {gate}"
                )
        self.stdout.write(
            "\n* proposed (top two by score)   + confirmed in data/supply.json launch_metros"
        )
