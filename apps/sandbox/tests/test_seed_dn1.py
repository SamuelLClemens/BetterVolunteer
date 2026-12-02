"""The DN1 seed (Impact and Donate page): the made-up world has ten past volunteer days with a verified entry each, so the page prints that total and the other totals read "Fewer than 10"; the seed is safe to run twice and the Donate button stays off."""

import re

import pytest
from django.core.cache import cache
from django.core.management import call_command

from apps.core import markets
from apps.events.models import Event
from apps.hours.models import HourEntry
from apps.measures import impact_config, totals, windows

pytestmark = pytest.mark.django_db
FIGURES = re.compile(r'<span class="stat-figure impact-(\w+)">([^<]*)</span>')


def test_the_seeded_days_print_and_the_small_totals_stay_hidden(seeded, web):
    cache.clear()
    assert totals.for_country("US", windows.current()).days >= 10
    web.cookies[markets.COOKIE] = "US"
    html = web.get("/en/impact/").content.decode()
    shown = dict(
        zip(
            ("hours", "days", "nonprofits", "members", "given", "donated"),
            FIGURES.findall(html),
            strict=False,
        )
    )
    assert shown["hours"][0] == "value"  # Sam Seasoned alone has about 1,280 verified hours
    assert shown["days"][0] == "value"
    assert shown["given"] == ("hidden", "Fewer than 10")
    assert shown["donated"] == ("hidden", "Fewer than 10")
    # No Donate section while its switch is OFF (site audit 2026-12-02).
    assert 'id="donate"' not in html


def test_the_seed_is_safe_to_run_twice(seeded):
    before = (Event.objects.count(), HourEntry.objects.count())
    call_command("seed_sandbox", verbosity=0)
    assert (Event.objects.count(), HourEntry.objects.count()) == before


def test_the_sandbox_does_not_force_the_donate_switch_on():
    assert impact_config.donate_open() is False
