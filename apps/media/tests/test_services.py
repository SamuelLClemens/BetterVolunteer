"""E1 acceptance: accepting, removing, opening and deleting stored images; the caps; the data export; off where the storage is not set."""

import json
import os
import re

import pytest
from django.core.files.base import ContentFile
from django.core.files.uploadedfile import SimpleUploadedFile

from apps.accounts import services as accounts
from apps.media import services, store
from apps.media.limits import Limits
from apps.media.models import Image
from apps.media.tests import images
from apps.media.tests.conftest import file_exists


def test_accept_keeps_a_clean_jpeg_under_a_random_key(owner, storage):
    row = services.accept(owner, ContentFile(images.jpeg(exif=images.exif_with_gps())), "photo")
    assert re.fullmatch(r"[0-9a-f]{32}", row.key)
    assert (row.owner, row.kind, row.removed) == (owner, "photo", None)
    assert file_exists(row)
    with services.open(row) as handle:
        kept = handle.read()
    assert row.size == len(kept)
    assert images.opened(kept).format == "JPEG"
    assert not images.opened(kept).getexif().get_ifd(images.GPS_IFD)


def test_the_upload_name_never_reaches_the_store(owner, storage):
    upload = SimpleUploadedFile("../../etc/evil name.jpg", images.jpeg(), "image/png")
    services.accept(owner, upload, "photo")
    services.accept(owner, SimpleUploadedFile("again.jpg", images.png()), "photo")
    names = os.listdir(os.path.join(storage.location, "images"))
    assert len(names) >= 2
    assert all(re.fullmatch(r"[0-9a-f]{32}\.jpg", name) for name in names)


def test_two_images_never_share_a_key(owner):
    keys = {services.accept(owner, ContentFile(images.jpeg()), "photo").key for _ in range(3)}
    assert len(keys) == 3


def test_a_refused_upload_stores_nothing(owner):
    for bad in (b"%PDF-1.4 not a picture", b"\xff\xd8\xff" + b"0" * (11 * 1024 * 1024)):
        with pytest.raises(services.ImageError):
            services.accept(owner, ContentFile(bad), "photo")
    assert not Image.objects.exists()


def test_an_image_kind_is_a_short_lower_case_word(owner):
    for kind in ("", "Photo", "../x", "a" * 30, "9lives"):
        with pytest.raises(ValueError, match="kind"):
            services.accept(owner, ContentFile(images.jpeg()), kind)


def test_off_without_the_storage_nothing_can_be_added(owner, settings):
    settings.STORAGES = {k: v for k, v in settings.STORAGES.items() if k != "images"}
    assert not services.enabled()
    with pytest.raises(services.Unavailable):
        services.accept(owner, ContentFile(images.jpeg()), "photo")
    assert not Image.objects.exists()


def test_a_member_keeps_a_limited_number_of_images(owner, monkeypatch):
    monkeypatch.setattr(services, "limits", lambda: Limits(live_per_owner=2, uploads_per_day=10))
    first = services.accept(owner, ContentFile(images.jpeg()), "photo")
    services.accept(owner, ContentFile(images.jpeg()), "banner")
    with pytest.raises(services.ImageError, match="most images"):
        services.accept(owner, ContentFile(images.jpeg()), "photo")
    services.remove(first)  # a removed image no longer counts as kept
    services.accept(owner, ContentFile(images.jpeg()), "photo")


def test_a_member_may_send_a_limited_number_in_a_day(owner, other, monkeypatch):
    monkeypatch.setattr(services, "limits", lambda: Limits(live_per_owner=10, uploads_per_day=2))
    for _ in range(2):
        services.remove(services.accept(owner, ContentFile(images.jpeg()), "photo"))
    with pytest.raises(services.ImageError, match="today"):
        services.accept(
            owner, ContentFile(images.jpeg()), "photo"
        )  # removing does not reset the count
    assert services.accept(
        other, ContentFile(images.jpeg()), "photo"
    )  # the cap is each member's own


def test_removing_deletes_the_file_and_keeps_the_row(stored, settle):
    key = stored.key
    assert file_exists(key)
    with settle():
        services.remove(stored)
    row = Image.objects.get(pk=stored.pk)
    assert row.removed is not None
    assert (row.kind, row.size) == ("photo", stored.size)  # the record stays
    assert row.key == ""  # the file is gone, so nothing points at it
    assert not file_exists(key)
    with pytest.raises(FileNotFoundError):
        services.open(row)


def test_removing_twice_changes_nothing(stored, settle):
    with settle():
        services.remove(stored)
    first = Image.objects.get(pk=stored.pk).removed
    with settle():
        services.remove(stored)
    assert Image.objects.get(pk=stored.pk).removed == first


def test_a_failed_delete_keeps_the_key_until_a_later_run_finishes_it(stored, settle, monkeypatch):
    key = stored.key
    real = store.delete
    monkeypatch.setattr(store, "delete", lambda key: False)
    with settle():
        services.remove(stored)
    row = Image.objects.get(pk=stored.pk)
    assert row.removed is not None and row.key == key  # out of use at once, file still waiting
    assert services.find(key, stored.owner) is None
    monkeypatch.setattr(store, "delete", real)
    assert services.finish_removals() == 1
    assert Image.objects.get(pk=stored.pk).key == ""
    assert not file_exists(key)
    assert services.finish_removals() == 0


def test_deleting_the_account_deletes_its_files_and_rows_and_only_those(owner, other, settle):
    mine = [
        services.accept(owner, ContentFile(images.jpeg()), kind) for kind in ("photo", "banner")
    ]
    theirs = services.accept(other, ContentFile(images.jpeg()), "photo")
    gone = services.accept(owner, ContentFile(images.jpeg()), "photo")
    services.remove(gone)
    with settle():
        owner.delete()
    assert not Image.objects.filter(pk__in=[row.pk for row in [*mine, gone]]).exists()
    assert not any(file_exists(row) for row in mine)
    assert file_exists(theirs)
    assert Image.objects.filter(pk=theirs.pk).exists()


def test_a_deletion_that_rolls_back_loses_no_file(owner, django_capture_on_commit_callbacks):
    row = services.accept(owner, ContentFile(images.jpeg()), "photo")
    with django_capture_on_commit_callbacks(execute=False) as callbacks:
        owner.delete()
    assert callbacks, "the file goes only after the deletion commits"
    assert file_exists(row)  # nothing ran yet: a rollback would have left the file in place


def test_the_export_lists_metadata_and_never_the_file_or_its_key(owner, other, settle):
    live = services.accept(owner, ContentFile(images.jpeg()), "photo")
    dropped = services.accept(owner, ContentFile(images.jpeg()), "banner")
    services.accept(other, ContentFile(images.jpeg()), "photo")
    with settle():
        services.remove(dropped)
    listed = accounts.export_data(owner)["images"]
    assert [row["kind"] for row in listed] == ["photo", "banner"]
    assert listed[0]["size_bytes"] == live.size
    assert listed[0]["removed"] is None and listed[1]["removed"]
    assert all(set(row) == {"kind", "size_bytes", "created", "removed"} for row in listed)
    text = json.dumps(accounts.export_data(owner))
    assert live.key not in text
    assert accounts.export_data(other)["images"][0]["kind"] == "photo"
    assert len(accounts.export_data(other)["images"]) == 1


def test_no_module_asks_the_storage_for_an_address():
    """Serving always streams the bytes: no code path may build a bucket or signed URL."""
    here = os.path.dirname(os.path.dirname(__file__))
    for name in ("store.py", "services.py", "views.py"):
        with open(os.path.join(here, name), encoding="utf-8") as source:
            assert ".url(" not in source.read(), name
