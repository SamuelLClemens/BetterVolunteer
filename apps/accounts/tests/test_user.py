"""User model tests: email identity, normalisation, superuser flags and the admin add page."""

import pytest
from django.contrib.auth import get_user_model

pytestmark = pytest.mark.django_db


def test_create_user_normalises_email_and_needs_no_password():
    user = get_user_model().objects.create_user("Volunteer@Example.COM")
    assert user.email == "volunteer@example.com"
    assert not user.has_usable_password()


def test_email_is_required():
    with pytest.raises(ValueError):
        get_user_model().objects.create_user("")


def test_superuser_flags():
    admin = get_user_model().objects.create_superuser("admin@example.com", "pw-for-tests-only")
    assert admin.is_staff and admin.is_superuser


def test_admin_add_user_page_renders(admin_client):
    assert admin_client.get("/en/admin/accounts/user/add/").status_code == 200
