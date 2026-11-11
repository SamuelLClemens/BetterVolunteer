"""Privacy page tests (H4): open to everyone, describes the location checks as built (when, what is dropped, what is kept, who sees it, the choice, how long), in right-to-left too, and linked from the footer."""

import pytest
from django.urls import reverse
from django.utils import translation

from apps.checkin.policy import policy


@pytest.fixture(autouse=True)
def english():
    """Each test starts in English, so a language another test activated cannot leak into `reverse`."""
    with translation.override("en"):
        yield


@pytest.mark.parametrize("lang", ["en", "he", "ar", "ru"])
def test_every_language_renders_for_a_visitor(client, lang):
    response = client.get(f"/{lang}/privacy/")
    assert response.status_code == 200
    direction = "rtl" if lang in ("he", "ar") else "ltr"
    assert f'<html lang="{lang}" dir="{direction}">' in response.content.decode()


def test_it_says_what_the_location_checks_do(client):
    html = client.get(reverse("pages:privacy")).content.decode()
    assert f"every {policy().every_minutes} minutes" in html
    for sentence in (
        "Never when the page is closed or hidden, never in the background",
        "not saved on our servers and not in your browser",
        "how many readings were inside, outside or unusable",
        "never a position",
        "You can say no. You can still check in",
        "Until you delete your account",
    ):
        assert sentence in html


def test_the_ten_minutes_it_names_are_the_ones_the_page_uses(client):
    assert policy().every_minutes == 10 and policy().recover.total_seconds() == 600


def test_the_footer_links_to_it(client):
    html = client.get(reverse("pages:home")).content.decode()
    assert f'href="{reverse("pages:privacy")}"' in html


def test_it_says_visits_are_counted_with_a_service_that_names_what_it_keeps(client):
    html = client.get(reverse("pages:privacy")).content.decode()
    assert "how we count visits" in html
    assert (
        "If you are not signed in, we count visits to our public pages with GoatCounter, "
        "a service that says it stores no IP address and sets no cookie." in html
    )
