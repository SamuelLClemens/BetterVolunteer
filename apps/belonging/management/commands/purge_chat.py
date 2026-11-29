"""Management command: delete the messages of day chats that closed more than the kept number of days ago (SO2). A message with an open report stays until staff settle it. Safe to run more than once a day; `notify_openings` runs it too while chat is on."""

from django.core.management.base import BaseCommand

from apps.belonging import chat


class Command(BaseCommand):
    help = "Delete the messages of day chats that closed a while ago."

    def handle(self, *args, **options):
        self.stdout.write(f"{chat.purge()} chat messages deleted")
