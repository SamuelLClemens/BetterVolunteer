"""The old Israeli addresses on the United States site: with the switch on, an Israeli organization, day, profile, browse and nonprofit page answer 301 to the same path and query on the Israeli host; nothing else does (not a post, a United States object, a list, or any request while the switch is off or on the Israeli site itself); the sitemap drops Israeli pages and robots.txt keeps them crawlable so the 301 can be read."""

from dataclasses import replace

import pytest
from django.test import Client
from django.urls import reverse

from apps.accounts.models import User
from apps.core.tests import test_cs1_world as cs1
from apps.countrysplit import config, redirects
from apps.events.tests.conftest import make_day
from apps.orgs import services
from apps.orgs.tests.conftest import DETAILS
from apps.profiles.models import Profile

HOST = "il.bettervolunteer.org"
FILE = config.settings  # the reader of the shipped file (the root conftest pins the switch off)
QUERY = "?page=2&q=caf%C3%A9"


@pytest.fixture
def world(db):  # noqa: ARG001
    return {code: cs1.build(code) for code in ("IL", "US")}


@pytest.fixture
def on(monkeypatch):
    shipped = config.settings()
    monkeypatch.setattr(
        config, "settings", lambda: replace(shipped, redirects_enabled=True, target_host=HOST)
    )


def families(side, code):
    return {
        "organization": reverse("orgs:page", kwargs={"org": side.org.slug}),
        "day": reverse("events:detail", kwargs={"pk": side.day.pk}),
        "day calendar file": reverse("events:ics", kwargs={"pk": side.day.pk}),
        "profile": reverse("profiles:detail", kwargs={"handle": side.handle}),
        "browse": reverse("orgs:browse", kwargs={"country": code}),
        "nonprofit page": reverse(
            "orgs:listed", kwargs={"country": code, "number": cs1.NUMBER[code]}
        ),
        "organization (manage)": reverse("orgs:dashboard", kwargs={"org": side.org.slug}),
    }


def test_the_shipped_switch_is_on_and_the_file_names_the_israeli_host():
    shipped = FILE()
    assert shipped.redirects_enabled is True
    assert shipped.target_host == HOST and shipped.country == "IL" and shipped.hold_days == 30


@pytest.mark.parametrize(
    "family",
    [
        "organization",
        "day",
        "day calendar file",
        "profile",
        "browse",
        "nonprofit page",
        "organization (manage)",
    ],
)
@pytest.mark.parametrize("method", ["get", "head"])
def test_each_israeli_family_answers_301_with_the_query_kept(world, on, family, method):
    path = families(world["IL"], "IL")[family]
    response = getattr(Client(), method)(path + QUERY)
    assert response.status_code == 301
    assert response["Location"] == f"https://{HOST}{path}{QUERY}"


def test_a_page_that_answers_404_today_keeps_answering_as_it_does(world, on):
    """A private profile or a nonprofit and day still waiting for approval are never forwarded to a stranger: the redirect would say they exist."""
    il = world["IL"]
    profile = Profile.objects.get(user=il.user)
    profile.visibility = "private"
    profile.save()
    pending = services.register(
        User.objects.get(email="il.other@example.com"),
        {**DETAILS, "name": "Waiting Org", "country": "IL", "city": "Tel Aviv"},
    )
    waiting_day = make_day(pending, title="Waiting day", country="IL", city="Tel Aviv")
    cases = {
        reverse("profiles:detail", kwargs={"handle": il.handle}): il.user,
        reverse("orgs:page", kwargs={"org": pending.slug}): User.objects.get(
            email="il.other@example.com"
        ),
        reverse("events:detail", kwargs={"pk": waiting_day.pk}): User.objects.get(
            email="il.other@example.com"
        ),
    }
    for path, owner in cases.items():
        stranger = Client().get(path)
        assert stranger.status_code == 404, path
        mine = Client()
        mine.force_login(owner)
        assert mine.get(path).status_code == 301, path  # its own team and owner are sent on


def test_the_language_prefix_is_kept(world, on):
    path = families(world["IL"], "IL")["organization"].replace("/en/", "/he/", 1)
    assert Client().get(path)["Location"] == f"https://{HOST}{path}"


@pytest.mark.parametrize("family", ["organization", "day", "profile", "browse", "nonprofit page"])
def test_a_united_states_object_never_redirects(world, on, family):
    response = Client().get(families(world["US"], "US")[family])
    assert response.status_code != 301


def test_nothing_else_redirects(world, on):
    client = Client()
    il = world["IL"]
    posts = [
        reverse("events:join", kwargs={"pk": il.day.pk}),
        reverse("events:leave", kwargs={"pk": il.day.pk}),
    ]
    for path in posts:
        assert client.post(path).status_code != 301
    others = [
        "/en/", "/en/nonprofits/", "/en/levels/", "/en/plans/", "/en/waitlist/", "/en/nonprofits/find/",
        reverse("jobs:detail", kwargs={"pk": il.job.pk}),
        reverse("messaging:detail", kwargs={"pk": il.message.pk}),
        reverse("orgs:find"), "/robots.txt", "/sitemap.xml", "/health", "/en/login/",
    ]  # fmt: skip
    for path in others:
        assert client.get(path).status_code != 301, path


def test_with_the_switch_off_nothing_redirects(world):
    for path in families(world["IL"], "IL").values():
        assert Client().get(path + QUERY).status_code != 301


def test_the_israeli_site_itself_never_redirects(world, on, settings):
    settings.BV_COUNTRY = "IL"
    for path in families(world["IL"], "IL").values():
        assert Client().get(path).status_code != 301


def test_a_broken_file_means_off(tmp_path, monkeypatch):
    bad = tmp_path / "countrysplit.json"
    bad.write_text('{"redirects_enabled": true, "target_host": "bad host/x"}')
    monkeypatch.setattr(config, "SOURCE", bad)
    FILE.cache_clear()
    try:
        assert FILE().redirects_enabled is False
        monkeypatch.setattr(config, "settings", FILE)
        assert redirects.hidden() == ()
    finally:
        FILE.cache_clear()


def sitemap(client):
    return client.get("/sitemap.xml").content.decode()


def listed(body, name, **kwargs):
    return f"<loc>http://testserver{reverse(name, kwargs=kwargs)}</loc>" in body


def test_the_sitemap_lists_israeli_pages_until_the_switch_is_on(world):
    il, us = world["IL"], world["US"]
    body = sitemap(Client())
    for side in (il, us):
        assert listed(body, "orgs:page", org=side.org.slug)
        assert listed(body, "events:detail", pk=side.day.pk)


def test_the_sitemap_drops_israeli_pages_once_the_switch_is_on(world, on):
    il, us = world["IL"], world["US"]
    body = sitemap(Client())
    assert not listed(body, "orgs:page", org=il.org.slug)
    assert not listed(body, "events:detail", pk=il.day.pk)
    assert listed(body, "orgs:page", org=us.org.slug)
    assert listed(body, "events:detail", pk=us.day.pk)


def test_robots_keeps_israeli_register_pages_crawlable_only_while_they_redirect(
    world, on, monkeypatch
):
    text = Client().get("/robots.txt").content.decode()
    assert "Allow: /*/nonprofits/IL/browse/" in text and "Allow: /*/nonprofits/IL/*/" in text
    assert "Sitemap:" in text
    monkeypatch.undo()
    shipped = config.settings()
    monkeypatch.setattr(config, "settings", lambda: replace(shipped, redirects_enabled=False))
    assert "Allow:" not in Client().get("/robots.txt").content.decode()
