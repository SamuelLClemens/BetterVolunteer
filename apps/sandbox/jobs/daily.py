"""The daily jobs that exist today: reminders and confirmations (remind_days) and openings plus find digests (notify_openings)."""

from io import StringIO

from django.core.management import call_command

from apps.sandbox.registry import job


def _run(command):
    out = StringIO()
    call_command(command, stdout=out)
    return out.getvalue().strip().splitlines()


@job("remind_days", "Reminders for tomorrow's days and confirmations two days ahead")
def remind_days():
    return _run("remind_days")


@job(
    "notify_openings",
    "Tell members about days that opened near them, and send saved-search digests",
)
def notify_openings():
    return _run("notify_openings")
