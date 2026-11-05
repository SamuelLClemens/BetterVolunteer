"""Client-address tests for allauth's per-address limits: behind Cloud Run one visitor is one counter, never the proxy and never an address the visitor wrote; both a count too low and a count too high are shown to fail."""

import pytest

from .client_address import post_as, prod_count
from .test_login import LOGIN

JOIN = "/en/join/"
LIMIT = 20  # allauth's `signup` and `request_login_code` limits: 20 a minute for one address
A, B = (
    "203.0.113.9",
    "203.0.113.77",
)  # two visitors, as Cloud Run saw them (documentation addresses)


def limited(response):
    """Sign-up answers 429; the log-in form is shown again with allauth's message."""
    return response.status_code == 429 or b"Too many" in response.content


def tries(client, path, visitor, number, rotate=False):
    """Which of `number` posts from one visitor were refused; `rotate` gives each a different header of the visitor's own.

    The email is new each time, so allauth's separate limit per email (3 a minute) never answers instead of the address limit.
    """
    spoof = lambda n: (f"198.51.100.{n}",) if rotate else ()  # noqa: E731
    return [
        limited(post_as(client, path, {"email": f"nobody{n}@example.com"}, visitor, *spoof(n)))
        for n in range(number)
    ]


def test_production_trusts_exactly_one_proxy():
    assert prod_count() == 1


@pytest.mark.django_db
@pytest.mark.parametrize("path", [JOIN, LOGIN])
def test_with_the_production_count_a_visitor_is_stopped_alone(client, settings, path):
    settings.ALLAUTH_TRUSTED_PROXY_COUNT = prod_count()
    assert tries(client, path, A, LIMIT + 3) == [False] * LIMIT + [True] * 3
    assert tries(client, path, B, 1) == [False]  # the next visitor is not slowed by the first


@pytest.mark.django_db
@pytest.mark.parametrize("path", [JOIN, LOGIN])
def test_with_the_production_count_a_header_the_visitor_wrote_changes_nothing(
    client, settings, path
):
    settings.ALLAUTH_TRUSTED_PROXY_COUNT = prod_count()
    assert tries(client, path, A, LIMIT + 3, rotate=True) == [False] * LIMIT + [True] * 3


@pytest.mark.django_db
@pytest.mark.parametrize("path", [JOIN, LOGIN])
def test_without_the_count_one_visitor_stops_the_whole_site(client, settings, path):
    settings.ALLAUTH_TRUSTED_PROXY_COUNT = (
        0  # allauth's default: the header is ignored and REMOTE_ADDR is the proxy
    )
    assert tries(client, path, A, LIMIT) == [False] * LIMIT
    assert tries(client, path, B, 1) == [True]


@pytest.mark.django_db
@pytest.mark.parametrize("path", [JOIN, LOGIN])
def test_a_count_too_high_lets_a_visitor_choose_their_own_address(client, settings, path):
    settings.ALLAUTH_TRUSTED_PROXY_COUNT = prod_count() + 1  # reads the entry the visitor wrote
    assert not any(tries(client, path, A, LIMIT + 5, rotate=True))
