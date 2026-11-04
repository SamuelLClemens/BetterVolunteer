"""E1 acceptance: who may fetch an image at /images/<key>/ (owner yes; another member, staff and anonymous no), the headers, no bucket address, off without the storage."""

import pytest
from django.core.files.base import ContentFile
from django.core.files.storage import storages
from django.urls import reverse

from apps.media import services, visibility
from apps.media.tests import images
from apps.media.tests.conftest import file_exists

pytestmark = pytest.mark.django_db


def url(row_or_key):
    key = row_or_key if isinstance(row_or_key, str) else row_or_key.key
    return reverse("media:image", kwargs={"key": key})


def stored_bytes(row):
    with services.open(row) as handle:
        return handle.read()


def test_the_address_has_no_language_prefix(stored):
    assert url(stored) == f"/images/{stored.key}/"


def test_the_owner_gets_the_bytes_with_private_headers(client, owner, stored):
    client.force_login(owner)
    response = client.get(url(stored))
    assert response.status_code == 200
    assert response["Content-Type"] == "image/jpeg"
    assert b"".join(response.streaming_content) == stored_bytes(stored)
    assert response["Cache-Control"] == "private, no-cache"
    assert response["X-Robots-Tag"] == "noindex, nofollow"
    assert response["X-Content-Type-Options"] == "nosniff"
    assert response["Content-Security-Policy"] == "default-src 'none'; sandbox"
    assert response["Content-Disposition"] == "inline"  # no file name in any header
    assert response["ETag"] == f'"{stored.key}"'
    assert "Cookie" in response["Vary"]


def test_anonymous_another_member_and_staff_all_get_the_same_404(client, other, staff, stored):
    answers = []
    for person in (None, other, staff):
        client.logout()
        if person:
            client.force_login(person)
        response = client.get(url(stored))
        answers.append((response.status_code, response.content))
    assert [status for status, _body in answers] == [404, 404, 404]
    assert len({body for _status, body in answers}) == 1


def test_every_refusal_is_the_same_404(client, owner, other, stored, settle):
    removed = services.accept(owner, ContentFile(images.jpeg()), "photo")
    with settle():
        services.remove(removed)
    removed_key = removed.key  # still set on the object; the row's own key was cleared
    client.force_login(other)
    refusals = [
        client.get(url(stored)),  # someone else's
        client.get(url("0" * 32)),  # unknown
        client.get(url("not-a-key")),  # not shaped like a key
        client.get(url("A" * 32)),  # upper case is not a key
        client.get(url(removed_key)),  # removed
    ]
    client.force_login(owner)
    refusals.append(client.get(url(removed_key)))  # even its owner: it is gone
    assert {response.status_code for response in refusals} == {404}
    assert len({response.content for response in refusals}) == 1


def test_only_safe_methods(client, owner, stored):
    client.force_login(owner)
    assert client.head(url(stored)).status_code == 200
    assert client.post(url(stored)).status_code == 405
    assert client.delete(url(stored)).status_code == 405


def test_a_matching_etag_gets_304_but_only_after_the_access_check(client, owner, other, stored):
    tag = f'"{stored.key}"'
    client.force_login(owner)
    response = client.get(url(stored), headers={"If-None-Match": tag})
    assert response.status_code == 304 and not response.content
    assert response["Cache-Control"] == "private, no-cache"
    client.force_login(other)
    assert client.get(url(stored), headers={"If-None-Match": tag}).status_code == 404


def test_default_deny_without_a_registered_rule_even_for_a_public_looking_kind(
    client, other, stored
):
    assert stored.kind == "photo"
    client.force_login(other)
    assert client.get(url(stored)).status_code == 404


def test_a_registered_rule_for_the_kind_opens_it_to_those_it_allows(
    client, owner, other, stored, monkeypatch
):
    allowed_for = {other.pk}
    monkeypatch.setitem(
        visibility._rules,
        "photo",
        lambda image, viewer: viewer.is_authenticated and viewer.pk in allowed_for,
    )
    client.force_login(other)
    assert client.get(url(stored)).status_code == 200
    client.logout()
    assert client.get(url(stored)).status_code == 404  # the rule says no to anonymous
    allowed_for.clear()
    client.force_login(other)
    assert client.get(url(stored)).status_code == 404
    client.force_login(owner)
    assert client.get(url(stored)).status_code == 200  # the owner never depends on the rule


def test_a_rule_is_for_its_own_kind_and_never_for_a_removed_image(
    client, owner, stored, settle, monkeypatch
):
    monkeypatch.setitem(visibility._rules, "banner", lambda image, viewer: True)
    assert client.get(url(stored)).status_code == 404  # kind "photo" has no rule
    monkeypatch.setitem(visibility._rules, "photo", lambda image, viewer: True)
    assert client.get(url(stored)).status_code == 200  # anonymous, allowed by the rule
    with settle():
        services.remove(stored)
    assert client.get(url(stored.key)).status_code == 404


def test_off_where_the_storage_is_not_configured_every_route_is_404(
    client, owner, other, stored, settings
):
    key = stored.key
    settings.STORAGES = {k: v for k, v in settings.STORAGES.items() if k != "images"}
    for person in (None, owner, other):
        client.logout()
        if person:
            client.force_login(person)
        assert client.get(url(key)).status_code == 404
    assert client.get(url("0" * 32)).status_code == 404


def test_no_address_in_a_response_points_at_the_bucket(client, owner, stored, monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("the storage was asked for an address")

    monkeypatch.setattr(storages["images"], "url", forbidden, raising=False)
    monkeypatch.setattr(storages["images"], "get_signed_url", forbidden, raising=False)
    client.force_login(owner)
    response = client.get(url(stored))
    assert response.status_code == 200 and "Location" not in response
    assert not any(
        "googleapis" in value.lower() or "storage.cloud" in value.lower()
        for value in response.headers.values()
    )
    assert file_exists(stored)  # the bytes came from the store, through this view
