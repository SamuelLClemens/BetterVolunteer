"""The switches and numbers of socials (SO3): everything ships off, the numbers are sane, and a part that is off draws nothing and asks the database nothing."""

import json
from pathlib import Path

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from apps.socials import config
from apps.socials.models import Social

from .conftest import propose, was_there

pytestmark = pytest.mark.django_db


def test_every_switch_ships_off_in_the_data_file():
    data = json.loads(Path("data/socials.json").read_text())
    flags = {key: value for key, value in data.items() if isinstance(value, bool)}
    assert set(flags) == {
        "socials_enabled",
        "alcohol_enabled",
        "sponsored_enabled",
        "minors_enabled",
    }
    assert not any(flags.values())


def test_the_functions_read_the_data_file():
    assert not config.socials_enabled()
    assert not config.alcohol_enabled()
    assert not config.sponsored_enabled()
    assert not config.minors_enabled()
    assert config.capacity_range() == (4, 40)


def test_the_day_page_draws_nothing_and_asks_nothing_while_off(
    client, pledged, shop_owner, day, volunteer
):
    was_there(day, volunteer)
    propose(pledged, day, shop_owner)
    client.force_login(volunteer)
    url = reverse("events:detail", kwargs={"pk": day.pk})
    client.get(url)  # warm the caches
    with CaptureQueriesContext(connection) as queries:
        body = client.get(url).content.decode()
    assert "After the day: a social" not in body and "socials.css" not in body
    assert not [q for q in queries if "socials_" in q["sql"]]


def test_the_manage_page_is_a_404_while_off(client, pledged, shop_owner):
    client.force_login(shop_owner)
    assert client.get(reverse("socials:manage", kwargs={"org": pledged.slug})).status_code == 404
    assert Social.objects.count() == 0
