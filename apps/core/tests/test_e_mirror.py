"""Package E, mirror forwarding: on a one-country site (BV_COUNTRY, set here in the test settings only) with `mirror_enabled` on, a GET or HEAD for the other country's nonprofit, day or profile answers 302 to the same path and query on that country's host from the static table; everything else, and everything while the switch is off, keeps the 404 of CS1, and the CS3 redirect still runs first."""

from dataclasses import replace

import pytest
from django.test import Client
from django.urls import reverse

from apps.accounts.models import User
from apps.core import bridge, data
from apps.core.tests import test_cs1_world as cs1
from apps.countrysplit import config as split_config
from apps.events.tests.conftest import make_day
from apps.orgs import services
from apps.orgs.tests.conftest import DETAILS
from apps.profiles.models import Profile

HOST = {"US": "bettervolunteer.org", "IL": "il.bettervolunteer.org"}
QUERY = "?page=2&q=caf%C3%A9"


@pytest.fixture
def world(db):  # noqa: ARG001
    return {code: cs1.build(code) for code in ("IL", "US")}


@pytest.fixture
def on(monkeypatch):
    shipped = bridge.settings()
    monkeypatch.setattr(bridge, "settings", lambda: replace(shipped, mirror_enabled=True))


def forwarded(side, code):
    return {
        "organization": reverse("orgs:page", kwargs={"org": side.org.slug}),
        "day": reverse("events:detail", kwargs={"pk": side.day.pk}),
        "day calendar file": reverse("events:ics", kwargs={"pk": side.day.pk}),
        "profile": reverse("profiles:detail", kwargs={"handle": side.handle}),
        "browse": reverse("orgs:browse", kwargs={"country": code}),
        "nonprofit page": reverse(
            "orgs:listed", kwargs={"country": code, "number": cs1.NUMBER[code]}
        ),
    }


@pytest.mark.parametrize(("here", "there"), [("US", "IL"), ("IL", "US")])
@pytest.mark.parametrize(
    "family", ["organization", "day", "day calendar file", "profile", "browse", "nonprofit page"]
)
@pytest.mark.parametrize("method", ["get", "head"])
def test_the_other_countrys_page_goes_to_its_own_host(
    world, on, settings, here, there, family, method
):
    settings.BV_COUNTRY = here
    path = forwarded(world[there], there)[family]
    response = getattr(Client(), method)(path + QUERY)
    assert response.status_code == 302
    assert response["Location"] == f"https://{HOST[there]}{path}{QUERY}"


@pytest.mark.parametrize("here", ["US", "IL"])
def test_with_the_switch_off_the_other_countrys_pages_stay_404(world, settings, here):
    settings.BV_COUNTRY = here
    there = "IL" if here == "US" else "US"
    for path in forwarded(world[there], there).values():
        assert Client().get(path + QUERY).status_code == 404, path


def test_this_countrys_own_pages_are_shown_not_forwarded(world, on, settings):
    settings.BV_COUNTRY = "US"
    for name, path in forwarded(world["US"], "US").items():
        response = Client().get(path)
        assert response.status_code not in (301, 302), (
            name
        )  # the browse lists keep their own switch
        assert not response.has_header("Location"), name


def test_nothing_but_the_six_pages_is_forwarded(world, on, settings):
    settings.BV_COUNTRY = "US"
    il, client = world["IL"], Client()
    assert client.post(reverse("events:join", kwargs={"pk": il.day.pk})).status_code == 404
    assert client.post(reverse("orgs:page", kwargs={"org": il.org.slug})).status_code == 404
    for path in (
        reverse("orgs:dashboard", kwargs={"org": il.org.slug}),
        reverse("jobs:detail", kwargs={"pk": il.job.pk}),
        reverse("messaging:detail", kwargs={"pk": il.message.pk}),
        "/en/nonprofits/find/?country=IL",
    ):
        assert client.get(path).status_code == 404, path


def test_an_unknown_address_is_never_guessed_onto_the_other_host(world, on, settings):
    settings.BV_COUNTRY = "IL"
    for path in (
        reverse("orgs:page", kwargs={"org": "no-such-org"}),
        reverse("events:detail", kwargs={"pk": 987654}),
        reverse("profiles:detail", kwargs={"handle": "no-such-person"}),
    ):
        assert Client().get(path).status_code == 404, path


def test_a_page_that_answers_404_today_is_never_forwarded_to_a_stranger(world, on, settings):
    settings.BV_COUNTRY = "US"
    il = world["IL"]
    profile = Profile.objects.get(user=il.user)
    profile.visibility = "private"
    profile.save()
    owner = User.objects.get(email="il.other@example.com")
    pending = services.register(
        owner, {**DETAILS, "name": "Waiting Org", "country": "IL", "city": "Tel Aviv"}
    )
    waiting_day = make_day(pending, title="Waiting day", country="IL", city="Tel Aviv")
    for path in (
        reverse("profiles:detail", kwargs={"handle": il.handle}),
        reverse("orgs:page", kwargs={"org": pending.slug}),
        reverse("events:detail", kwargs={"pk": waiting_day.pk}),
    ):
        assert Client().get(path).status_code == 404, path


def test_the_host_never_comes_from_the_request(world, on, settings):
    settings.BV_COUNTRY = "US"
    settings.ALLOWED_HOSTS = ["*"]
    path = forwarded(world["IL"], "IL")["organization"]
    response = Client().get(
        path, HTTP_HOST="evil.example.com", HTTP_X_FORWARDED_HOST="evil.example.com"
    )
    assert response["Location"] == f"https://{HOST['IL']}{path}"


def test_a_table_host_equal_to_this_site_is_refused_so_nothing_loops(
    world, on, settings, monkeypatch
):
    settings.BV_COUNTRY = "US"
    real = data.load
    monkeypatch.setattr(
        data,
        "load",
        lambda name, country=None: (
            {"host": "testserver.example.org"}
            if (name, country) == ("market", "IL")
            else real(name, country)
        ),
    )
    settings.ALLOWED_HOSTS = ["testserver.example.org", "testserver"]
    path = forwarded(world["IL"], "IL")["organization"]
    assert Client().get(path, HTTP_HOST="testserver.example.org").status_code == 404


def test_a_bad_host_in_the_table_forwards_nothing(world, on, settings, monkeypatch):
    settings.BV_COUNTRY = "US"
    real = data.load
    monkeypatch.setattr(
        data,
        "load",
        lambda name, country=None: (
            {"host": "evil.example.com/x"}
            if (name, country) == ("market", "IL")
            else real(name, country)
        ),
    )
    assert Client().get(forwarded(world["IL"], "IL")["browse"]).status_code == 404


def test_the_two_market_site_forwards_nothing(world, on, settings):
    settings.BV_COUNTRY = ""
    response = Client().get(forwarded(world["IL"], "IL")["organization"])
    assert response.status_code == 200


def test_the_cs3_redirect_still_runs_first_on_the_united_states_site(
    world, on, settings, monkeypatch
):
    settings.BV_COUNTRY = "US"
    shipped = split_config.settings()
    monkeypatch.setattr(split_config, "settings", lambda: replace(shipped, redirects_enabled=True))
    path = forwarded(world["IL"], "IL")["organization"]
    response = Client().get(path)
    assert response.status_code == 301 and response["Location"] == f"https://{HOST['IL']}{path}"
