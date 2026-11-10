"""Management command: send the reminder for every volunteer day that starts tomorrow. Safe to run more than once a day; the go-live session schedules it daily."""

from django.core.management.base import BaseCommand

from apps.events import reminders


class Command(BaseCommand):
    help = "Remind the people signed up for tomorrow's volunteer days (each person once per day)."

    def handle(self, *args, **options):
        days, made = reminders.remind()
        self.stdout.write(f"{days} days, {made} reminders")
