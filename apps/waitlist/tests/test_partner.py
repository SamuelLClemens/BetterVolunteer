"""The founding-partner form (slice L6a): the waiting list with door business plus the business's name, category and city. Same answer, same limits and same honeypot as the plain list; the door is never asked."""

import pytest
from django.core import mail

from apps.waitlist import config
from apps.waitlist.models import Entry

from .conftest import shape

PARTNER = "/en/waitlist/partner/"
FORM = {
    "email": "bea@example.com",
    "org_name": "Sample Bakery",
    "category": "food",
    "country": "US",
    "city": "Austin",
    "language": "en",
    "consent": "on",
}


def send(client, email="bea@example.com", **over):
    return client.post(PARTNER, {**FORM, "email": email, **over})


pytestmark = pytest.mark.django_db


def test_the_partner_page_has_the_form_without_scripts_or_inline_styles(client):
    response = client.get(PARTNER)
    html = response.content.decode()
    for name in (
        "email",
        "org_name",
        "category",
        "country",
        "city",
        "language",
        "consent",
        "wl_extra",
    ):
        assert f'name="{name}"' in html, name
    assert 'name="door"' not in html  # a business is not asked who it is
    assert "<script" not in html.replace("<script src=", "") and 'style="' not in html
    assert response["X-Robots-Tag"] == "noindex" and "No IP address is stored" in html


def test_a_business_joins_as_door_business_with_its_name_category_and_city(client):
    response = send(client, "Bea@Example.com ", org_name="  Sample   Bakery ", city=" Austin  ")
    assert response.status_code == 302 and response["Location"] == "/en/waitlist/thanks/"
    entry = Entry.objects.get()
    assert (entry.email, entry.door, entry.org_name, entry.category, entry.city) == (
        "bea@example.com",
        "business",
        "Sample Bakery",
        "food",
        "Austin",
    )
    assert (entry.country, entry.language) == ("US", "en") and entry.org_number == ""
    assert len(mail.outbox) == 1  # the same double opt-in email as any entry


def test_the_door_in_a_posted_form_cannot_change_who_joined(client):
    send(client, door="member")
    assert Entry.objects.get().door == "business"


@pytest.mark.parametrize("missing", ["org_name", "category", "country", "city", "consent", "email"])
def test_each_answer_is_required(client, missing):
    response = client.post(PARTNER, {k: v for k, v in FORM.items() if k != missing})
    assert response.status_code == 200 and "errorlist" in response.content.decode()
    assert not Entry.objects.exists() and not mail.outbox


def test_a_category_that_is_not_in_the_list_is_refused(client):
    response = send(client, category="weapons")
    assert response.status_code == 200 and not Entry.objects.exists()


def test_a_listed_address_gets_the_same_answer_and_nothing_changes(client):
    first = send(client)
    again = send(client, org_name="Another Name", category="grocery")
    assert (first.status_code, first["Location"]) == (again.status_code, again["Location"])
    assert Entry.objects.count() == 1 and Entry.objects.get().org_name == "Sample Bakery"
    assert len(mail.outbox) == 1
    page = client.get("/en/waitlist/thanks/")
    assert shape(page) == shape(client.get("/en/waitlist/thanks/"))


def test_the_honeypot_gets_the_usual_answer_and_keeps_nothing(client):
    response = send(client, wl_extra="http://spam.example")
    assert response.status_code == 302 and response["Location"] == "/en/waitlist/thanks/"
    assert not Entry.objects.exists() and not mail.outbox


def test_one_address_is_slowed_after_its_tries(client):
    limit = config.settings().address_tries
    for _ in range(limit):
        assert send(client).status_code == 302
    blocked = send(client)
    assert blocked.status_code == 429 and b"Too many tries" in blocked.content


def test_the_hebrew_form_starts_in_israel_and_in_hebrew(client):
    html = client.get("/he/waitlist/partner/").content.decode()
    assert 'dir="rtl"' in html and '<option value="IL" selected' in html
    assert 'name="language" value="he"' in html


def test_the_confirmation_is_written_in_the_language_of_the_page(client):
    send(client, language="he")
    assert Entry.objects.get().language == "he"


def test_partner_only_accepts_get_and_post(client):
    assert client.put(PARTNER).status_code == 405
