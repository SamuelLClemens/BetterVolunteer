"""The master key in the sandbox banner: who you are, Switch person to every test person in one tap, a signed-out visitor, the Admin link for staff only, and nothing of it off the sandbox host."""

import pytest

from apps.sandbox import switcher
from apps.sandbox.people import BY_KEY

pytestmark = pytest.mark.django_db


def _switch_links(html):
    return [p for p in switcher.people() if p.name in html]


def test_a_visitor_sees_the_switch_with_every_person_grouped_by_track(seeded, web):
    html = web.get("/en/").content.decode()
    assert "You are: <b>a signed-out visitor</b>" in html
    assert "Switch person" in html and html.count("sandbox-banner") == 1
    for title, _ in switcher.GROUPS:
        assert title in html
    assert len(_switch_links(html)) == len(switcher.people())
    assert "/en/admin/" not in html, "the Admin link is for staff only"


@pytest.mark.parametrize("key", ["seasoned", "coordinator", "business", "lead"])
def test_a_switch_link_signs_in_as_that_person_from_any_page(seeded, web, key):
    html = web.get("/en/").content.decode()
    person = BY_KEY[key]
    start = html.index(person.name)
    href = html.rindex('href="', 0, start) + len('href="')
    url = html[href : html.index('"', href)]
    page = web.get(url, follow=True)
    assert page.context["user"].email == person.email
    assert f"You are: <b>{person.name}</b> ({person.label})" in page.content.decode()


def test_staff_see_the_admin_link_and_it_opens(seeded, web):
    web.post("/sandbox/in/", {"person": "staff"})
    html = web.get("/en/", follow=True).content.decode()
    assert 'href="/en/admin/"' in html
    assert web.get("/en/admin/").status_code == 200


def test_be_a_signed_out_visitor_ends_the_session(seeded, web):
    web.post("/sandbox/in/", {"person": "seasoned"})
    page = web.get("/sandbox/out/", follow=True)
    assert not page.context["user"].is_authenticated
    assert "You are: <b>a signed-out visitor</b>" in page.content.decode()


def test_another_host_gets_the_plain_banner_and_no_sign_out(seeded, client, settings):
    settings.ALLOWED_HOSTS = [*settings.ALLOWED_HOSTS, "elsewhere.test"]
    html = client.get("/en/", HTTP_HOST="elsewhere.test").content.decode()
    assert "Test site: made-up people" in html and "Switch person" not in html
    assert client.get("/sandbox/out/", HTTP_HOST="elsewhere.test").status_code == 404


def test_a_browser_that_asks_for_gzip_still_gets_the_banner(seeded, web):
    response = web.get("/en/", HTTP_ACCEPT_ENCODING="gzip, deflate, br")
    assert "Content-Encoding" not in response
    assert "Switch person" in response.content.decode()
