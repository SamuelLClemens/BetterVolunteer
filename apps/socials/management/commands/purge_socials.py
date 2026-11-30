"""Management command: delete the replies to socials that started more than the kept number of days ago (SO3). Safe to run more than once a day; `notify_openings` runs it too while socials are on."""

from django.core.management.base import BaseCommand

from apps.socials import purge


class Command(BaseCommand):
    help = "Delete the replies to socials that started a while ago."

    def handle(self, *args, **options):
        self.stdout.write(f"{purge.run()} socials replies deleted")
