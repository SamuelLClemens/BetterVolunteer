"""Management command: send the digests of saved Find searches that are due (FD1). The daily `notify_openings` job also runs it, so no new job is needed; safe to run more than once a day."""

from django.core.management.base import BaseCommand

from apps.nearme.find import digest


class Command(BaseCommand):
    help = "Email members who saved a Find search the new opportunities that match it."

    def handle(self, *args, **options):
        self.stdout.write(f"{digest.send_due()} digests")
