"""Management command: send the status reminders due today (S2). Safe to run twice a day; the go-live session schedules it daily, once the switch is on."""

from django.core.management.base import BaseCommand

from apps.levels import reminders


class Command(BaseCommand):
    help = "Send each member's status reminder that is due (at most one a month; each once)."

    def handle(self, *args, **options):
        checked, sent = reminders.run()
        self.stdout.write(f"{checked} members checked, {sent} reminders")
