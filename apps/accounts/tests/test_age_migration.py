"""The birth-date migration (BVA-16) applied and reversed on a live schema with an old account in it: runs on whatever database the tests use, so in CI it is PostgreSQL. An account made before the column keeps working, the new column allows empty, and going back drops only that column."""

import pytest
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

BEFORE = ("accounts", "0005_p2_assisted_and_team_sources")
AFTER = ("accounts", "0006_birth_date")


def columns():
    with connection.cursor() as cursor:
        return {
            col.name: col.null_ok
            for col in connection.introspection.get_table_description(cursor, "accounts_user")
        }


def migrate_to(target):
    executor = MigrationExecutor(connection)
    executor.migrate([target])
    return executor.loader.project_state([target]).apps


@pytest.mark.django_db(transaction=True)
def test_the_migration_applies_and_reverses_with_an_old_account_in_place():
    try:
        apps = migrate_to(BEFORE)
        assert "birth_date" not in columns()
        old = apps.get_model("accounts", "User").objects.create(email="before@example.com")

        apps = migrate_to(AFTER)
        assert columns()["birth_date"] is True  # empty allowed: old rows need no value
        kept = apps.get_model("accounts", "User").objects.get(pk=old.pk)
        assert kept.email == "before@example.com" and kept.birth_date is None

        apps = migrate_to(BEFORE)  # reversing drops only the new column
        assert "birth_date" not in columns()
        assert apps.get_model("accounts", "User").objects.filter(pk=old.pk).exists()
    finally:
        migrate_to(AFTER)
    assert "birth_date" in columns()
