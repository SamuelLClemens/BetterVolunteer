"""Writing the journal (JR1): a new entry is Only me, the day and nonprofit must be ones the member has verified hours for, the words are bounded, a delete removes the stored photos, and a no-photos day refuses photos on both paths."""

import io

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image as Picture

from apps.audience.models import ONLY_ME
from apps.media import limits, store
from apps.media.models import Image
from apps.media.tests import images
from apps.memories import services
from apps.memories.models import Entry, NoPhotos
from apps.memories.services import JournalError

from .conftest import file_exists, photo, worked

pytestmark = pytest.mark.django_db


def test_a_new_entry_is_only_me(journal_on, volunteer):
    entry = services.create(volunteer, "  I sorted coats.  ")
    assert entry.audience == ONLY_ME and entry.body == "I sorted coats."
    assert entry.lists.count() == 0


def test_nothing_is_written_while_the_switch_is_off(volunteer):
    with pytest.raises(JournalError):
        services.create(volunteer, "Hello")


@pytest.mark.parametrize("text", ["", "   ", None])
def test_empty_words_are_refused(journal_on, volunteer, text):
    with pytest.raises(JournalError):
        services.create(volunteer, text)


def test_too_long_words_are_refused(journal_on, volunteer, monkeypatch):
    monkeypatch.setattr("apps.memories.config.entry_max_chars", lambda: 10)
    with pytest.raises(JournalError):
        services.create(volunteer, "x" * 11)


def test_the_daily_cap_holds(journal_on, volunteer, monkeypatch):
    monkeypatch.setattr("apps.memories.config.entries_per_day", lambda: 2)
    services.create(volunteer, "One")
    services.create(volunteer, "Two")
    with pytest.raises(JournalError):
        services.create(volunteer, "Three")


def test_a_day_needs_verified_hours(journal_on, volunteer, day):
    with pytest.raises(JournalError):
        services.create(volunteer, "Not mine", day_id=day.pk)
    worked(volunteer, day)
    assert services.create(volunteer, "Mine", day_id=day.pk).day == day


def test_pending_hours_do_not_count(journal_on, volunteer, day):
    entry = worked(volunteer, day)
    entry.status = "pending"
    entry.save()
    with pytest.raises(JournalError):
        services.create(volunteer, "Not yet", day_id=day.pk)


def test_a_day_brings_its_nonprofit(journal_on, volunteer, vera_day):
    entry = services.create(volunteer, "Mine", day_id=vera_day.pk)
    assert entry.org == vera_day.org


def test_a_nonprofit_needs_verified_hours(journal_on, volunteer, second_volunteer, vera_day):
    with pytest.raises(JournalError):
        services.create(second_volunteer, "Not theirs", org_id=vera_day.org_id)
    assert services.create(volunteer, "Mine", org_id=vera_day.org_id).org == vera_day.org


def test_a_made_up_day_is_refused(journal_on, volunteer):
    with pytest.raises(JournalError):
        services.create(volunteer, "Nope", day_id="abc")


def test_update_changes_words_and_tie(journal_on, volunteer, vera_day):
    entry = services.create(volunteer, "First")
    services.update(entry, "Second", day_id=vera_day.pk)
    entry.refresh_from_db()
    assert (entry.body, entry.day) == ("Second", vera_day)
    services.update(entry, "Third")
    entry.refresh_from_db()
    assert entry.day is None


def test_a_photo_is_stored_without_location_data(photos_on, volunteer, storage):
    entry = services.create(volunteer, "With a photo")
    image = services.add_photo(entry, photo())
    with storage.open(store.name(image.key)) as stored:
        data = stored.read()
    exif = Picture.open(io.BytesIO(data)).getexif()
    assert not dict(exif) and not exif.get_ifd(images.GPS_IFD)
    assert b"SyntheticCam" not in data and b"GPS" not in data


def test_photos_need_their_switch(journal_on, volunteer):
    entry = services.create(volunteer, "No switch")
    with pytest.raises(JournalError):
        services.add_photo(entry, photo())


def test_the_photo_cap_holds(photos_on, volunteer, monkeypatch):
    monkeypatch.setattr("apps.memories.config.photos_per_entry", lambda: 1)
    entry = services.create(volunteer, "Two photos")
    services.add_photo(entry, photo())
    with pytest.raises(JournalError):
        services.add_photo(entry, photo())


def test_a_bad_file_is_refused_and_nothing_is_kept(photos_on, volunteer):
    entry = services.create(volunteer, "Bad file")
    with pytest.raises(JournalError):
        services.add_photo(entry, SimpleUploadedFile("x.jpg", b"not a picture", "image/jpeg"))
    assert entry.photos.count() == 0


def test_a_no_photos_day_refuses_photos(photos_on, volunteer, no_photos_day):
    worked(volunteer, no_photos_day)
    entry = services.create(volunteer, "Shelter", day_id=no_photos_day.pk)
    with pytest.raises(JournalError):
        services.add_photo(entry, photo())
    assert not entry.photos.exists()


def test_a_marked_day_refuses_photos_too(photos_on, volunteer, vera_day):
    NoPhotos.objects.create(event=vera_day)
    entry = services.create(volunteer, "Marked", day_id=vera_day.pk)
    with pytest.raises(JournalError):
        services.add_photo(entry, photo())


def test_tying_an_entry_with_photos_to_a_no_photos_day_is_refused(
    photos_on, volunteer, no_photos_day
):
    worked(volunteer, no_photos_day)
    entry = services.create(volunteer, "Photo first")
    services.add_photo(entry, photo())
    with pytest.raises(JournalError):
        services.update(entry, "Photo first", day_id=no_photos_day.pk)
    entry.refresh_from_db()
    assert entry.day is None


def test_deleting_an_entry_removes_its_photos(photos_on, volunteer, settle):
    entry = services.create(volunteer, "Gone soon")
    image = services.add_photo(entry, photo())
    with settle():
        services.delete(entry)
    assert not Entry.objects.filter(pk=entry.pk).exists()
    image.refresh_from_db()
    assert image.removed is not None
    assert not file_exists(image)


def test_removing_one_photo(photos_on, volunteer, settle):
    entry = services.create(volunteer, "Two")
    services.add_photo(entry, photo())
    services.add_photo(entry, photo())
    first = entry.photos.first()
    image = first.image
    with settle():
        services.remove_photo(entry, first.pk)
    assert entry.photos.count() == 1
    image.refresh_from_db()
    assert image.removed is not None
    with pytest.raises(JournalError):
        services.remove_photo(entry, first.pk)


def test_the_journal_does_not_use_up_the_photo_allowance(photos_on, volunteer, monkeypatch):
    monkeypatch.setattr(
        limits, "limits", lambda: limits.Limits(live_per_owner=1, uploads_per_day=50)
    )
    entry = services.create(volunteer, "Many")
    services.add_photo(entry, photo())
    services.add_photo(entry, photo())
    assert Image.objects.filter(owner=volunteer, kind="journal").count() == 2
