"""Tests: pages are compressed for public visitors only, never for a session, a sign-in or a link token (package C)."""

import gzip

import pytest
from django.conf import settings
from django.http import HttpResponse
from django.test import RequestFactory

from apps.core.compress import GuardedGZipMiddleware, may_compress

pytestmark = pytest.mark.django_db

GZIP = {"HTTP_ACCEPT_ENCODING": "gzip, br"}


def test_a_public_page_is_compressed_and_round_trips(client):
    plain = client.get("/en/")
    packed = client.get("/en/", **GZIP)
    assert packed.status_code == 200
    assert packed["Content-Encoding"] == "gzip"
    assert "Accept-Encoding" in packed["Vary"]
    assert gzip.decompress(packed.content) == plain.content
    assert len(packed.content) < len(plain.content)


def test_find_is_compressed_and_keeps_its_no_store_header(client):
    packed = client.get("/en/find/", **GZIP)
    assert packed["Content-Encoding"] == "gzip"
    assert "no-store" in packed["Cache-Control"]
    assert "private" in packed["Cache-Control"]
    assert "Content-Security-Policy" in packed or "Content-Security-Policy-Report-Only" in packed


def test_no_gzip_without_the_request_for_it(client):
    assert "Content-Encoding" not in client.get("/en/")


def test_two_responses_differ_in_length_so_it_cannot_be_measured_exactly(client):
    sizes = {len(client.get("/en/", **GZIP).content) for _ in range(12)}
    assert len(sizes) > 1


def test_a_visitor_with_a_session_cookie_is_never_compressed(client):
    client.cookies[settings.SESSION_COOKIE_NAME] = "x"
    assert "Content-Encoding" not in client.get("/en/find/", **GZIP)


def test_a_signed_in_member_is_never_compressed(client, volunteer):
    client.force_login(volunteer)
    assert "Content-Encoding" not in client.get("/en/", **GZIP)


@pytest.mark.parametrize(
    "path", ["/en/login/", "/en/accounts/login/", "/en/admin/login/", "/en/join/"]
)
def test_sign_in_and_account_pages_are_never_compressed(client, path):
    assert "Content-Encoding" not in client.get(path, **GZIP)


def _check(
    path, method="get", content_type="text/html; charset=utf-8", status=200, match_kwargs=None
):
    request = getattr(RequestFactory(), method)(path)
    if match_kwargs is not None:
        request.resolver_match = type("M", (), {"kwargs": match_kwargs})()
    response = HttpResponse("x" * 500, content_type=content_type, status=status)
    return may_compress(request, response)


def test_the_rule_in_one_place():
    assert _check("/en/find/")
    assert not _check("/en/find/s/abc/", match_kwargs={"token": "abc"})
    assert not _check("/en/find/", method="post")
    assert not _check("/en/find/", status=302)
    assert not _check("/en/find/", content_type="image/png")
    assert not _check("/en/accounts/password/")


def test_a_download_is_not_compressed():
    request = RequestFactory().get("/en/impact/export/", **GZIP)
    response = HttpResponse("x" * 500, content_type="text/plain")
    response["Content-Disposition"] = "attachment; filename=a.txt"
    assert "Content-Encoding" not in GuardedGZipMiddleware(lambda r: response).process_response(
        request, response
    )
