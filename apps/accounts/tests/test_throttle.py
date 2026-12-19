"""BV2-7: sign-in throttling is proven, not assumed: too many code requests for one address, too many requests from one address of the network, and guessing a sign-in code all stop."""

import pytest
from django.core import mail

from apps.accounts.tests.test_login import request_code


@pytest.mark.django_db
def test_one_address_gets_three_codes_a_minute_and_no_more(client, member):
    answers = [request_code(client, member.email) for _ in range(6)]
    assert [a.status_code for a in answers[:3]] == [302, 302, 302]
    assert all(a.status_code == 200 for a in answers[3:])  # the form again, with a refusal
    assert len(mail.outbox) == 3


@pytest.mark.django_db
def test_one_network_address_cannot_ask_for_codes_without_end(client):
    answers = [request_code(client, f"nobody{n}@example.com").status_code for n in range(25)]
    assert answers[:20] == [302] * 20
    assert answers[20:] == [200] * 5
    assert mail.outbox == []  # unknown addresses never get an email, throttled or not


@pytest.mark.django_db
def test_a_code_cannot_be_guessed_without_end(client, member, code_sent):
    confirm = request_code(client, member.email)["Location"]
    right = code_sent()
    for _ in range(3):
        assert client.post(confirm, {"code": "WRONG-01"}).status_code in (200, 302)
    # after a few wrong tries the code is spent: the right one no longer signs in
    response = client.post(confirm, {"code": right})
    assert response.status_code == 302 and "/home/" not in response["Location"]
    assert client.get("/en/home/").status_code == 302  # still signed out
