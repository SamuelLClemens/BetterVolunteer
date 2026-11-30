"""What socials keep about members (SO3): replies are private (no admin page, listed in the data export, deleted after their keep period), and a business's partner record is not touched by a member's data."""

from datetime import timedelta

import pytest
from django.contrib import admin

from apps.accounts import services as accounts
from apps.socials import purge
from apps.socials.models import Reply, Social

from .conftest import go, was_there

pytestmark = pytest.mark.django_db


def test_replies_are_not_in_the_admin():
    assert Reply not in admin.site._registry
    assert Social in admin.site._registry


def test_the_admin_page_of_socials_is_read_only(social, rf):
    model_admin = admin.site._registry[Social]
    request = rf.get("/")
    assert not model_admin.has_add_permission(request)
    assert not model_admin.has_delete_permission(request, social)
    assert {field.name for field in Social._meta.fields} <= set(
        model_admin.get_readonly_fields(request, social)
    )


def test_the_export_lists_the_members_own_replies_and_no_other_name(
    social, day, volunteer, second_volunteer
):
    was_there(day, volunteer, second_volunteer)
    go(day, volunteer, social, "going")
    go(day, second_volunteer, social, "no")
    text = str(accounts.export_data(volunteer))
    assert "Evening coat sort" in text and "going" in text
    assert second_volunteer.display_name not in text and second_volunteer.email not in text


def test_a_reply_is_deleted_after_its_keep_period(social, day, volunteer, second_volunteer):
    go(day, volunteer, social, "going")
    Social.objects.filter(pk=social.pk).update(starts_at=social.starts_at - timedelta(days=60))
    go(day, second_volunteer, social, "going")
    assert purge.run() == 2
    assert not Reply.objects.exists() and Social.objects.filter(pk=social.pk).exists()


def test_a_recent_reply_is_kept(social, day, volunteer):
    go(day, volunteer, social, "going")
    assert purge.run() == 0 and Reply.objects.count() == 1
