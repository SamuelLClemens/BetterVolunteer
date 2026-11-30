"""The two daily jobs' entry points (docs/OPS.md, Daily jobs): they run with no arguments and a second run the same day tells no one twice."""

from io import StringIO

import pytest
from django.core.management import call_command

pytestmark = pytest.mark.django_db


def run(name):
    out = StringIO()
    call_command(name, stdout=out)
    return out.getvalue().strip()


def test_remind_days_runs_on_an_empty_database_twice():
    assert (
        run("remind_days")
        == "0 days, 0 reminders\n0 days, 0 confirmations\n0 nonprofits, 0 response nudges"
    )
    assert (
        run("remind_days")
        == "0 days, 0 reminders\n0 days, 0 confirmations\n0 nonprofits, 0 response nudges"
    )


def test_notify_openings_runs_on_an_empty_database_twice():
    assert run("notify_openings") == "0 notices\n0 find digests"
    assert run("notify_openings") == "0 notices\n0 find digests"
