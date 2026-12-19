"""BV2-7: the cookie wording in the privacy draft matches the cookies the site really sets: which ones, when, how long, who can read them."""

import json

import pytest
from django.conf import settings

from apps.accounts.tests.test_login import request_code
from apps.core import markets
from apps.pages import drafts


def wording():
    page = json.loads(drafts.DRAFTS.read_text("utf-8"))["pages"]["privacy"]
    section = next(s for s in page["sections"] if s["heading"] == "Cookies and counting")
    return " ".join(section["body"])


@pytest.mark.django_db
def test_pages_a_visitor_only_reads_set_no_cookie(client):
    for url in ("/en/", "/en/opportunities/", "/en/privacy/"):
        assert not client.get(url).cookies, url


@pytest.mark.django_db
def test_a_form_page_sets_only_the_security_cookie_and_it_lasts_about_a_year(client):
    cookies = client.get("/en/login/").cookies
    assert set(cookies) == {"csrftoken"}
    assert cookies["csrftoken"]["max-age"] == settings.CSRF_COOKIE_AGE
    assert 360 * 86400 <= settings.CSRF_COOKIE_AGE <= 366 * 86400  # "about a year"


@pytest.mark.django_db
def test_asking_for_a_code_sets_the_session_cookie_for_14_days_and_scripts_cannot_read_it(
    client, member
):
    cookies = request_code(client, member.email).cookies
    assert set(cookies) <= {"sessionid", "messages", "csrftoken"}
    assert cookies["sessionid"]["max-age"] == settings.SESSION_COOKIE_AGE == 14 * 86400
    assert cookies["sessionid"]["httponly"] and cookies["sessionid"]["samesite"] == "Lax"
    assert cookies["messages"]["httponly"]


def test_the_country_cookie_lasts_the_days_the_data_file_says():
    assert markets.cookie_settings()["max_age"] == markets.config()["cookie_days"] * 86400
    assert markets.cookie_settings()["httponly"] is True


def test_the_draft_names_every_cookie_and_its_lifetime():
    text = wording()
    for name in ("sessionid", "csrftoken", "messages", "bv_market"):
        assert name in text, name
    assert "14 days" in text and f"{markets.config()['cookie_days']} days" in text
    assert "secure cookies" in text


def test_the_draft_makes_no_claim_about_a_consent_banner():
    text = wording().lower()
    for word in ("consent", "banner", "needs to work", "strictly necessary"):
        assert word not in text, word
