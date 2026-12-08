"""BV-P10: the home page answers HEAD and GET, a doubled slash (`/en//`) is a plain 404, and no path that starts with slashes is ever redirected to another host."""

from urllib.parse import unquote, urlsplit

import pytest

HOST = "testserver"


@pytest.mark.django_db
@pytest.mark.parametrize("method", ["get", "head"])
def test_the_home_page_answers_head_and_get(client, method):
    assert getattr(client, method)("/en/").status_code == 200


@pytest.mark.django_db
@pytest.mark.parametrize("method", ["get", "head"])
def test_a_doubled_slash_after_the_language_is_a_plain_404(client, method):
    """The audit of 2026-12-08 joined `/en/` and `/` into `/en//`: that address does not exist, so 404 is right."""
    response = getattr(client, method)("/en//")
    assert response.status_code == 404
    assert "Location" not in response


@pytest.mark.django_db
@pytest.mark.parametrize(
    "path",
    [
        "//evil.example",
        "//evil.example/",
        "///evil.example/",
        "/en//evil.example/",
        "/en//evil.example",
        "/%2F%2Fevil.example/",
        "/en/%2F%2Fevil.example",
        "/\\evil.example/",
    ],
)
def test_a_path_starting_with_slashes_never_redirects_to_another_host(client, path):
    """The raw path is set as the server passes it (decoded); `client.get("//x")` would read `x` as a host instead."""
    response = client.get("/", PATH_INFO=unquote(path))
    if 300 <= response.status_code < 400:
        target = urlsplit(response["Location"])
        assert target.netloc in ("", HOST), response["Location"]
        assert not response["Location"].startswith(("//", "/\\")), response["Location"]
    else:
        assert response.status_code == 404
