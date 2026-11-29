"""The journal pages (JR1): every page is a 404 while its switch is off, a visitor is sent to log in, a member writes, edits, deletes and adds photos, another member gets a 404 on someone's Only me entry, and pages are never indexed or cached."""

import io

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from PIL import Image as Picture

from apps.audience.models import ONLY_ME
from apps.media import store
from apps.media.tests import images
from apps.memories import services
from apps.memories.models import Entry

from .conftest import photo, worked

pytestmark = pytest.mark.django_db

NAMES = ["list", "new"]


def url(name, *args):
    return reverse(f"memories:{name}", args=args)


@pytest.mark.parametrize("name", NAMES)
def test_pages_are_404_while_the_switch_is_off(client, volunteer, name):
    client.force_login(volunteer)
    assert client.get(url(name)).status_code == 404


def test_the_detail_page_is_404_while_the_switch_is_off(client, journal_on, monkeypatch, volunteer):
    entry = services.create(volunteer, "Hi")
    client.force_login(volunteer)
    monkeypatch.setattr("apps.memories.config.journal_enabled", lambda: False)
    assert client.get(url("detail", entry.pk)).status_code == 404


@pytest.mark.parametrize("name", NAMES)
def test_a_visitor_is_sent_to_log_in(client, journal_on, name):
    response = client.get(url(name))
    assert response.status_code == 302 and "login" in response["Location"]


def test_a_member_writes_an_entry(client, journal_on, volunteer):
    client.force_login(volunteer)
    response = client.post(url("new"), {"body": "A quiet shift."})
    entry = Entry.objects.get()
    assert response.status_code == 302 and entry.audience == ONLY_ME
    page = client.get(url("detail", entry.pk))
    assert page.status_code == 200 and "A quiet shift." in page.content.decode()


def test_an_empty_entry_shows_the_reason_and_keeps_the_page(client, journal_on, volunteer):
    client.force_login(volunteer)
    response = client.post(url("new"), {"body": "  "})
    assert response.status_code == 200 and not Entry.objects.exists()
    assert "Write something first." in response.content.decode()


def test_the_list_shows_my_entries_only(client, journal_on, volunteer, second_volunteer):
    services.create(volunteer, "Vera wrote this")
    services.create(second_volunteer, "Walt wrote this")
    client.force_login(volunteer)
    html = client.get(url("list")).content.decode()
    assert "Vera wrote this" in html and "Walt wrote this" not in html


def test_pages_carry_noindex_and_are_not_cached(client, journal_on, volunteer):
    client.force_login(volunteer)
    entry = services.create(volunteer, "Hi")
    for target in (url("list"), url("new"), url("detail", entry.pk), url("edit", entry.pk)):
        response = client.get(target)
        assert "noindex" in response["X-Robots-Tag"], target
        assert "no-store" in response["Cache-Control"] or "no-cache" in response["Cache-Control"]


def test_edit_changes_the_words(client, journal_on, volunteer, vera_day):
    entry = services.create(volunteer, "First")
    client.force_login(volunteer)
    client.post(url("edit", entry.pk), {"body": "Second", "day": vera_day.pk})
    entry.refresh_from_db()
    assert entry.body == "Second" and entry.day == vera_day


def test_delete_is_post_only_and_removes_the_entry(client, journal_on, volunteer):
    entry = services.create(volunteer, "Hi")
    client.force_login(volunteer)
    assert client.get(url("delete", entry.pk)).status_code == 405
    assert client.post(url("delete", entry.pk)).status_code == 302
    assert not Entry.objects.exists()


def test_another_member_cannot_open_edit_or_delete_my_entry(
    client, journal_on, volunteer, second_volunteer
):
    entry = services.create(volunteer, "Private")
    client.force_login(second_volunteer)
    for name in ("detail", "edit"):
        assert client.get(url(name, entry.pk)).status_code == 404
    assert client.post(url("delete", entry.pk)).status_code == 404
    assert client.post(url("share", entry.pk), {"audience": "public"}).status_code == 404
    assert Entry.objects.filter(pk=entry.pk).exists()


def test_a_visitor_cannot_open_my_entry(client, journal_on, volunteer):
    entry = services.create(volunteer, "Private")
    assert client.get(url("detail", entry.pk)).status_code in (302, 404)


def test_a_shared_entry_shows_to_a_member_it_is_shared_with(
    client, sharing_on, volunteer, second_volunteer
):
    entry = services.create(volunteer, "For everyone")
    services.share(entry, "public")
    client.force_login(second_volunteer)
    response = client.get(url("detail", entry.pk))
    assert response.status_code == 200 and "For everyone" in response.content.decode()
    assert "noindex" in response["X-Robots-Tag"]


def test_a_photo_is_added_through_the_page_without_location_data(
    client, photos_on, volunteer, storage
):
    entry = services.create(volunteer, "Hi")
    client.force_login(volunteer)
    upload = SimpleUploadedFile("me.jpg", images.jpeg(exif=images.exif_with_gps()), "image/jpeg")
    assert client.post(url("photo_add", entry.pk), {"photo": upload}).status_code == 302
    image = entry.photos.get().image
    with storage.open(store.name(image.key)) as handle:
        data = handle.read()
    assert not dict(Picture.open(io.BytesIO(data)).getexif()) and b"SyntheticCam" not in data
    response = client.get(reverse("media:image", args=[image.key]))
    assert response.status_code == 200


def test_a_photo_on_a_no_photos_day_is_refused_through_the_page(
    client, photos_on, volunteer, no_photos_day
):
    worked(volunteer, no_photos_day)
    entry = services.create(volunteer, "Hi", day_id=no_photos_day.pk)
    client.force_login(volunteer)
    client.post(url("photo_add", entry.pk), {"photo": photo()})
    assert not entry.photos.exists()


def test_the_share_page_changes_the_audience(client, sharing_on, volunteer):
    entry = services.create(volunteer, "Hi")
    client.force_login(volunteer)
    client.post(url("share", entry.pk), {"audience": "connections"})
    entry.refresh_from_db()
    assert entry.audience == "connections"


def test_a_photo_can_be_removed_through_the_page(client, photos_on, volunteer, settle):
    entry = services.create(volunteer, "Hi")
    services.add_photo(entry, photo())
    row = entry.photos.get()
    client.force_login(volunteer)
    with settle():
        assert client.post(url("photo_remove", entry.pk, row.pk)).status_code == 302
    assert not entry.photos.exists()


def test_the_owner_page_is_one_per_query_budget(
    client, photos_on, volunteer, django_assert_max_num_queries
):
    entry = services.create(volunteer, "Hi")
    for _ in range(3):
        services.add_photo(entry, photo())
    client.force_login(volunteer)
    with django_assert_max_num_queries(40):
        assert client.get(url("detail", entry.pk)).status_code == 200
