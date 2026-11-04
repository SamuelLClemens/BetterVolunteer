"""Rate-limit store tests: the limits live in a table of the main database, so every Cloud Run instance counts in the same place, and the deploy can make that table again and again."""

from io import StringIO

import pytest
from django.conf import settings
from django.core.management import call_command
from django.db import connection

from apps.accounts.tests.test_login import request_code


def test_the_default_cache_is_the_shared_database_table():
    cache = settings.CACHES["default"]
    assert cache["BACKEND"] == "django.core.cache.backends.db.DatabaseCache"
    assert cache["LOCATION"] == "bv_cache"
    # Django's default of 300 would cull live counters at random
    assert cache["OPTIONS"]["MAX_ENTRIES"] >= 1000


@pytest.mark.django_db
def test_a_request_leaves_its_counters_in_the_table(client, member):
    request_code(client, member.email)
    with connection.cursor() as cursor:
        cursor.execute("SELECT cache_key FROM bv_cache")
        keys = [row[0] for row in cursor.fetchall()]
    assert any("allauth:rl:request_login_code" in key for key in keys), keys


@pytest.mark.django_db
def test_the_table_can_be_made_again_on_every_deploy():
    out = StringIO()
    call_command("createcachetable", stdout=out)  # the deploy runs it after every migrate
    assert "already exists" in out.getvalue()
