"""Client-address tests for the waiting list's per-browser limit: it counts the same address allauth counts, so one setting governs both, and a header the visitor wrote never changes which counter a try lands in."""

import pytest
from allauth.account.adapter import get_adapter
from django.test import RequestFactory

from apps.accounts.tests.client_address import PROXY, forwarded, post_as, prod_count
from apps.waitlist import config, throttle

from .conftest import FORM, JOIN

A, B = (
    "203.0.113.9",
    "203.0.113.77",
)  # two visitors, as Cloud Run saw them (documentation addresses)


def arrive(visitor, *spoofed, remote=PROXY):
    return RequestFactory().post(
        JOIN, REMOTE_ADDR=remote, HTTP_X_FORWARDED_FOR=forwarded(visitor, *spoofed)
    )


def join_as(client, visitor, number, rotate=False):
    """The statuses of `number` sign-ups from one visitor, each with a new email; `rotate` gives each a header of the visitor's own."""
    spoof = lambda n: (f"198.51.100.{n}",) if rotate else ()  # noqa: E731
    return [
        post_as(
            client, JOIN, {**FORM, "email": f"p{n}@example.com"}, visitor, *spoof(n)
        ).status_code
        for n in range(number)
    ]


@pytest.fixture
def production_count(settings):
    settings.ALLAUTH_TRUSTED_PROXY_COUNT = prod_count()


def test_the_counted_address_is_the_one_the_front_end_wrote(production_count):
    assert throttle.client_of(arrive(A)) == A
    assert (
        throttle.client_of(arrive(A, "6.6.6.6", "7.7.7.7")) == A
    )  # whatever the visitor sent comes first and is ignored


def test_without_a_forwarded_header_the_connection_address_is_counted(production_count):
    request = RequestFactory().post(JOIN, REMOTE_ADDR="198.51.100.4")
    assert throttle.client_of(request) == "198.51.100.4"


def test_one_ipv6_network_is_one_visitor_as_for_allauth(production_count):
    same = {throttle.client_of(arrive(f"2001:db8:1:2::{n:x}")) for n in (1, 2, 0xFFFF)}
    assert len(same) == 1
    assert throttle.client_of(arrive("2001:db8:1:3::1")) not in same


@pytest.mark.parametrize("count", [0, 1, 2, 3])
def test_the_waiting_list_and_allauth_agree_for_every_count(settings, count):
    settings.ALLAUTH_TRUSTED_PROXY_COUNT = count
    request = arrive("3.3.3.3", "1.1.1.1", "2.2.2.2")
    assert throttle.client_of(request) == get_adapter().get_client_ip(request)


@pytest.mark.django_db
def test_with_the_production_count_a_browser_is_stopped_alone(client, production_count):
    tries = config.settings().client_tries
    assert join_as(client, A, tries + 1) == [302] * tries + [429]
    assert join_as(client, B, 1) == [302]  # the next browser is not slowed by the first


@pytest.mark.django_db
def test_with_the_production_count_a_header_the_visitor_wrote_changes_nothing(
    client, production_count
):
    tries = config.settings().client_tries
    assert join_as(client, A, tries + 1, rotate=True) == [302] * tries + [429]


@pytest.mark.django_db
def test_two_tripped_honeypots_close_the_door_for_their_browser_only(client, production_count):
    for _ in range(config.settings().client_tries // config.settings().honeypot_weight):
        post_as(client, JOIN, {**FORM, "wl_extra": "x"}, A)
    assert join_as(client, A, 1) == [429]
    assert join_as(client, B, 1) == [302]


@pytest.mark.django_db
def test_without_the_count_one_browser_stops_the_whole_site(client, settings):
    settings.ALLAUTH_TRUSTED_PROXY_COUNT = 0  # the header is ignored and REMOTE_ADDR is the proxy
    tries = config.settings().client_tries
    assert join_as(client, A, tries) == [302] * tries
    assert join_as(client, B, 1) == [429]


@pytest.mark.django_db
def test_a_count_too_high_lets_a_browser_choose_its_own_address(client, settings):
    settings.ALLAUTH_TRUSTED_PROXY_COUNT = prod_count() + 1  # reads the entry the visitor wrote
    assert set(join_as(client, A, config.settings().client_tries + 3, rotate=True)) == {302}
