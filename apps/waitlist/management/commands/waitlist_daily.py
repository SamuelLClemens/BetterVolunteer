"""Daily waiting-list upkeep: delete entries nobody confirmed in time, then send waiting confirmations while the day's ceiling has room. Safe to run twice; the go-live session schedules it."""

from django.core.management.base import BaseCommand

from apps.waitlist import services


class Command(BaseCommand):
    help = "Purge unconfirmed waiting-list entries past their retention and send the confirmations that waited for room."

    def handle(self, *args, **options):
        purged = services.purge()
        sent, waiting, failed = services.send_pending()
        self.stdout.write(
            f"waiting list: purged {purged}, sent {sent}, still waiting {waiting}, failed {failed}"
        )
