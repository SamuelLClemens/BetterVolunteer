"""Shared fixtures for image tests: synthetic people at example.com, the private test storage and a way to run the work a commit triggers."""

import pytest
from django.core.files.base import ContentFile
from django.core.files.storage import storages
from django.utils import translation

from apps.media import services, store
from apps.media.tests import images


@pytest.fixture(autouse=True)
def english():
    """A page request leaves its language active; reverse() must start from English in every test."""
    translation.activate("en")
    yield
    translation.deactivate()


@pytest.fixture
def owner(db, django_user_model):
    return django_user_model.objects.create_user("olive@example.com", display_name="Olive")


@pytest.fixture
def other(db, django_user_model):
    return django_user_model.objects.create_user("otto@example.com", display_name="Otto")


@pytest.fixture
def staff(db, django_user_model):
    return django_user_model.objects.create_user(
        "sam@example.com", display_name="Sam", is_staff=True, is_superuser=True
    )


@pytest.fixture
def settle(django_capture_on_commit_callbacks):
    """`with settle():` runs what a real commit would run afterwards (a removed image's file is deleted then)."""
    return lambda: django_capture_on_commit_callbacks(execute=True)


@pytest.fixture
def storage():
    return storages["images"]


@pytest.fixture
def stored(owner):
    """One accepted image of the owner's, kind "photo"."""
    return services.accept(owner, ContentFile(images.jpeg()), "photo")


def file_exists(row_or_key):
    key = row_or_key if isinstance(row_or_key, str) else row_or_key.key
    return storages["images"].exists(store.name(key))
