"""The business page (slice L6a): the 5% offer leads, the founding-partner form sits on the page, the sample screens are labelled Sample, and the counts shown are real and appear only above the founder's floors."""

import json
import re
from pathlib import Path

import pytest
from django.test import override_settings
from django.utils import timezone

from apps.orgs import services as orgs
from apps.orgs.tests.conftest import DETAILS, make_user
from apps.pages import offer
from apps.rewards import catalog
from apps.waitlist.models import Entry

PAGE = "/en/businesses/"
IMAGES = Path(offer.__file__).parent / "static" / "pages" / "img"
pytestmark = pytest.mark.django_db


def html_of(client, path=PAGE):
    return client.get(path).content.decode()


def text_of(html):
    return " ".join(re.sub(r"<[^>]+>", " ", html.split("<main", 1)[1]).split())


@pytest.fixture
def floors(monkeypatch):
    """`floors(listed, waiting)` sets the two floors the page tests read."""

    def set_to(listed, waiting):
        monkeypatch.setattr(offer, "floors", lambda: offer.Floors(listed, waiting))

    return set_to


def confirmed(number, door="member"):
    for _ in range(number):
        Entry.objects.create(
            email=f"{door}{Entry.objects.count()}@example.com",
            door=door,
            country="US",
            language="en",
            consent_version="1",
            consent_at=timezone.now(),
            confirmed_at=timezone.now(),
        )


def nonprofits(number, status="approved"):
    for n in range(number):
        owner = make_user_unique(f"np{status}{n}")
        created = orgs.register(owner, {**DETAILS, "name": f"Shelter {status} {n}"})
        if status == "approved":
            orgs.review(created, "approved", None)


def make_user_unique(name):
    from django.contrib.auth import get_user_model

    return make_user(get_user_model(), name)


def test_the_offer_leads_and_the_form_comes_last(client):
    html = html_of(client)
    order = [
        html.index(marker)
        for marker in ('id="offer-title"', 'id="look-title"', 'id="steps-title"', 'id="partner"')
    ]
    assert order == sorted(order)
    assert html.index('id="page-title"') < order[0]
    assert text_of(html).count("5%") >= 2  # the headline and the offer's own number


def test_the_percent_is_the_pledges_own_number_never_typed_on_the_page(client, monkeypatch):
    monkeypatch.setattr(catalog, "base", lambda: catalog.Base(7))
    assert "<bdi>7%</bdi>" in html_of(client) and "<bdi>5%</bdi>" not in html_of(client)


def test_the_page_makes_no_promise_of_customers_or_volunteers(client):
    text = text_of(html_of(client)).lower()
    for phrase in ("customers", "guarantee", "volunteers near you", "will bring", "grow your"):
        assert phrase not in text, phrase


def test_the_founding_partner_form_posts_to_the_partner_page(client):
    html = html_of(client)
    assert 'action="/en/waitlist/partner/"' in html and 'href="#partner"' in html
    for name in ("email", "org_name", "category", "country", "city", "consent", "wl_extra"):
        assert f'name="{name}"' in html, name
    assert "<script" not in html.replace("<script src=", "") and 'style="' not in html


def test_a_signed_in_person_or_an_open_site_sees_register_not_the_form(client, django_user_model):
    with override_settings(INVITE_ONLY=False):
        html = html_of(client)
    assert 'href="/en/o/new/?kind=business"' in html and 'id="partner"' not in html
    client.force_login(make_user(django_user_model, "vera"))
    assert 'id="partner"' not in html_of(client)


def test_every_sample_screen_is_labelled_sample_in_the_page_and_in_the_picture(client):
    html = html_of(client)
    assert html.count('class="sample-tag">Sample<') == 3
    assert len(re.findall(r'<img src="[^"]*sample-[a-z]+[^"]*\.webp"[^>]*alt="Sample: ', html)) == 3
    assert "made up and none is real" in html
    for name in ("sample-perks.webp", "sample-scan.webp", "sample-card.webp"):
        data = (IMAGES / name).read_bytes()
        assert data[:4] == b"RIFF" and data[8:12] == b"WEBP", name  # a WebP file
        assert len(data) < 120_000, name  # a phone loads three of them


def test_the_screens_were_made_by_the_script_from_made_up_data():
    script = (Path(offer.__file__).parents[2] / "scripts" / "sample_shots.py").read_text()
    assert "SAMPLE" in script and "example.com" in script and "Sample Bakery" in script


def test_the_data_file_is_a_draft_with_two_whole_number_floors():
    data = json.loads(offer.SOURCE.read_text(encoding="utf-8"))
    assert data["_status"].startswith("DRAFT") and "founder to confirm" in data["_status"]
    assert set(data) == {"_status", "_about", "nonprofits_listed_from", "people_waiting_from"}
    assert offer.floors().nonprofits_listed_from >= 1 and offer.floors().people_waiting_from >= 1


@pytest.mark.parametrize("bad", [0, -3, 2.5, "10", True])
def test_a_floor_that_is_not_a_whole_number_of_one_or_more_is_refused(tmp_path, monkeypatch, bad):
    data = json.loads(offer.SOURCE.read_text(encoding="utf-8"))
    data["people_waiting_from"] = bad
    path = tmp_path / "business_offer.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    monkeypatch.setattr(offer, "SOURCE", path)
    offer.floors.cache_clear()
    try:
        with pytest.raises(ValueError, match="people_waiting_from"):
            offer.floors()
    finally:
        monkeypatch.undo()
        offer.floors.cache_clear()


def test_no_count_shows_below_its_floor(client, floors):
    floors(3, 3)
    confirmed(2)
    nonprofits(2)
    html = html_of(client)
    assert "Better Volunteer today" not in html and "Nonprofits listed" not in html


def test_each_count_shows_at_its_floor_and_is_the_real_number(client, floors):
    floors(2, 4)
    nonprofits(2)
    confirmed(3)
    html = html_of(client)
    assert (
        "Nonprofits listed</span> <strong>2</strong>" in html
        and "People on the waiting list" not in html
    )
    confirmed(2)  # 5 volunteers now
    html = html_of(client)
    assert "People on the waiting list</span> <strong>5</strong>" in html
    assert "not a promise to visit any business" in html


def test_only_confirmed_volunteers_and_approved_nonprofits_count(client, floors):
    floors(1, 1)
    confirmed(2)
    confirmed(3, door="business")  # a business on the list is not a volunteer
    Entry.objects.create(  # an unconfirmed address counts for nothing
        email="late@example.com",
        door="member",
        country="US",
        language="en",
        consent_version="1",
        consent_at=timezone.now(),
    )
    nonprofits(1)
    nonprofits(2, status="pending")  # not listed until approved
    counts = offer.counts()
    assert (counts.nonprofits, counts.people) == (1, 2)


def test_the_page_stays_out_of_shared_caches_because_it_carries_a_form_token(client):
    assert (
        "no-cache" in client.get(PAGE)["Cache-Control"]
        or "private" in client.get(PAGE)["Cache-Control"]
    )


def test_the_page_accepts_only_safe_methods(client):
    assert client.post(PAGE).status_code == 405
