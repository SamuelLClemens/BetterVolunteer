"""Email quota tests: an address with no account costs no email and sees the same screens as a real one, so nobody can spend the shared daily quota by asking for codes."""

import re

import pytest
from django.core import mail
from django.test import Client

LOGIN = "/en/login/"


def ask_and_look(address):
    """Ask for a sign-in code as a new visitor, then open the page it leads to: where it led, and that page with the address and form token removed."""
    visitor = Client()
    response = visitor.post(LOGIN, {"email": address})
    page = visitor.get(response["Location"])
    text = page.content.decode().replace(address, "ADDRESS")
    text = re.sub(r'name="csrfmiddlewaretoken" value="[^"]+"', 'name="csrfmiddlewaretoken"', text)
    return response.status_code, response["Location"], page.status_code, text


@pytest.mark.django_db
def test_an_unknown_address_sees_the_same_screens_and_costs_no_email(member):
    known = ask_and_look(member.email)
    assert len(mail.outbox) == 1  # the member's own code
    mail.outbox.clear()
    unknown = ask_and_look("nobody@example.com")
    assert mail.outbox == []
    assert unknown == known
    # the page shows the address that was typed, as it does for a member
    assert "ADDRESS" in unknown[3]


@pytest.mark.django_db
def test_one_visitor_asking_for_many_unknown_addresses_sends_nothing(client):
    # 30 is past the 20 a minute allauth allows from one address, so both the allowed and the refused are covered
    for number in range(30):
        client.post(LOGIN, {"email": f"nobody{number}@example.com"})
    assert mail.outbox == []
