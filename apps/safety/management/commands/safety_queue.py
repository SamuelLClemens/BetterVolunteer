"""Management command: print how many reports wait for staff, by kind, across profiles and images, journal entries, reviews and messages (E3b; counts only, no names, no text)."""

from django.core.management.base import BaseCommand

from apps.safety import queue


class Command(BaseCommand):
    help = "Print the open reports waiting for staff, by kind, and how many members are limited."

    def handle(self, *args, **options):
        for name, count in queue.open_counts().items():
            self.stdout.write(f"{name}: {count}")
