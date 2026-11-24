"""Management command: fill the sandbox with its made-up world. Safe to run again (it changes nothing that is already there); refuses outside the sandbox."""

from django.core.management.base import BaseCommand

from apps.sandbox import guard, seeding


class Command(BaseCommand):
    help = "Create the made-up people, nonprofits, days and activity of the sandbox (idempotent)."

    def handle(self, *args, **options):
        guard.require_for_command()
        for line in seeding.run():
            self.stdout.write(line)
