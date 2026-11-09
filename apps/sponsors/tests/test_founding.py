"""The plans page before any price exists (slice L6a): the four plans stay in the file but the page shows the founding-partner offer, with one action for each viewer, until the founder sets a price on a plan."""

import json
import re

import pytest
from django.test import override_settings
from django.urls import reverse

from apps.sponsors import catalog

pytestmark = pytest.mark.django_db


def page(client):
    return client.get(reverse("pages:plans")).content.decode()


def test_the_data_has_no_price_so_the_page_shows_the_offer_not_the_plans(client):
    html = page(client)
    assert catalog.prices_exist() is False and len(catalog.all_plans()) == 4  # the file stays
    assert "Be one of the first businesses on Better Volunteer" in html
    assert '<ul class="plans' not in html and "plan-band" not in html and "Starter" not in html
    assert "<bdi>5%</bdi>" in html and "No fee, no app and no contract" in html


def test_the_offer_says_nothing_about_prices_or_customers(client):
    text = re.sub(r"<[^>]+>", " ", page(client)).lower()
    for word in ("$", "per month", "customers", "guarantee", "sponsor "):
        assert word not in text, word


def test_a_visitor_is_offered_the_founding_partner_form_and_log_in(client):
    html = page(client)
    assert f'<a class="btn btn-primary" href="{reverse("pages:businesses")}#partner">' in html
    assert '<a class="btn btn-outline" href="/en/login/?next=/en/plans/">' in html
    assert "Choose Pro" not in html and 'action="/en/plans/choose/"' not in html


@override_settings(INVITE_ONLY=False)
def test_a_visitor_is_offered_to_join_once_sign_up_is_open(client):
    html = page(client)
    assert 'href="/en/join/?as=business"' in html and "#partner" not in html


def test_a_person_with_no_business_is_told_to_register_one(client, org, owner):
    client.force_login(owner)  # runs a nonprofit only
    assert 'href="/en/o/new/?kind=business"' in page(client)


def test_an_owner_is_sent_to_the_pledge_of_their_business(client, shop, shop_owner):
    client.force_login(shop_owner)
    assert f'href="{reverse("rewards:offers", kwargs={"org": shop.slug})}"' in page(client)


def test_the_launch_notice_still_shows_and_goes_with_its_switch(client, tmp_path, monkeypatch):
    assert "No business has joined yet" in page(client)
    data = json.loads(catalog.SOURCE.read_text(encoding="utf-8"))
    data["launch_notice"] = False
    path = tmp_path / "plans.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    monkeypatch.setattr(catalog, "SOURCE", path)
    catalog.launch_notice.cache_clear()
    try:
        assert "No business has joined yet" not in page(client)
    finally:
        monkeypatch.undo()
        catalog.launch_notice.cache_clear()


def test_a_price_in_the_file_brings_the_four_plans_back(client, tmp_path, monkeypatch):
    data = json.loads(catalog.SOURCE.read_text(encoding="utf-8"))
    data["plans"][2]["price"] = {"amount": 1200, "currency": "USD", "period": "month"}
    path = tmp_path / "plans.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    monkeypatch.setattr(catalog, "SOURCE", path)
    catalog.all_plans.cache_clear()
    try:
        html = page(client)
        assert catalog.prices_exist() is True and "plan-band" in html
        assert "Be one of the first businesses" not in html
    finally:
        monkeypatch.undo()
        catalog.all_plans.cache_clear()
