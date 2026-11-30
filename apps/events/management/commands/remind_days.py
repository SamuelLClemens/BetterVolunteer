"""Management command: send the reminder for every volunteer day that starts tomorrow. Safe to run more than once a day; the go-live session schedules it daily."""

from django.core.management.base import BaseCommand

from apps.events import reminders
from apps.responses import nudge
from apps.volunteers import confirm


class Command(BaseCommand):
    help = "Remind the people signed up for tomorrow's volunteer days (each person once per day)."

    def handle(self, *args, **options):
        days, made = reminders.remind()
        self.stdout.write(f"{days} days, {made} reminders")
        days, made = confirm.send()  # NP2: the same job asks the people signed up two days ahead
        self.stdout.write(f"{days} days, {made} confirmations")
        orgs, made = nudge.send()  # N1: the same job nudges teams with requests that wait
        self.stdout.write(f"{orgs} nonprofits, {made} response nudges")
