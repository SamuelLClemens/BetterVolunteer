"""The offers wall shows a business's stored logo (BZ1): `wall.logo_url` returns its address and nothing else on the wall changes, a chip with no logo or with the pictures switched off shows the first letter, and the logo costs no extra query."""

from dataclasses import replace

from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.test.utils import CaptureQueriesContext

from apps.benefits import wall
from apps.bizpage import config as bizpage_config
from apps.bizpage import pictures
from apps.orgs.tests.test_enrich_parts import picture

from .test_wall import WALL, chip_buttons, stock


def give_logo(shop, boss):
    upload = SimpleUploadedFile("l.jpg", picture((400, 400)), content_type="image/jpeg")
    pictures.replace(boss, shop, pictures.LOGO, upload)
    shop.refresh_from_db()
    return pictures.logo_address(shop)


def switched(monkeypatch, **changes):
    monkeypatch.setattr(
        bizpage_config, "settings", lambda: replace(bizpage_config.Settings(), **changes)
    )


def test_a_stored_logo_replaces_the_letter_on_the_chip(
    client, engine_on, members, make_offer, shop, shop_owner, monkeypatch
):
    (member,) = members(1)
    stock(make_offer())
    switched(monkeypatch, images_enabled=True)
    address = give_logo(shop, shop_owner)
    assert wall.logo_url(shop) == address == f"/images/{shop.logo.key}/"
    client.force_login(member)
    (chip,) = chip_buttons(client.get(WALL).content.decode())
    assert f'<img src="{address}" alt=""' in chip and 'aria-hidden="true">C</span>' not in chip


def test_the_letter_stays_while_the_pictures_are_off_or_there_is_no_logo(
    client, engine_on, members, make_offer, shop, shop_owner, monkeypatch
):
    (member,) = members(1)
    stock(make_offer())
    client.force_login(member)
    switched(monkeypatch, images_enabled=True)
    (chip,) = chip_buttons(client.get(WALL).content.decode())
    assert "<img" not in chip and 'aria-hidden="true">C</span>' in chip  # no logo yet
    give_logo(shop, shop_owner)
    switched(monkeypatch)  # pictures off again
    (chip,) = chip_buttons(client.get(WALL).content.decode())
    assert "<img" not in chip and wall.logo_url(shop) == ""


def test_the_logo_costs_no_extra_query(
    client, engine_on, members, make_offer, shop, shop_owner, monkeypatch
):
    (member,) = members(1)
    stock(make_offer())
    client.force_login(member)
    client.get(WALL)  # warm anything cached

    def queries():
        with CaptureQueriesContext(connection) as seen:
            assert client.get(WALL).status_code == 200
        return len(seen)

    switched(monkeypatch, images_enabled=True)
    without = queries()
    give_logo(shop, shop_owner)
    assert queries() == without
