"""Where the date of birth may be read, and that its migration is additive (BVA-16): the person's own export, no log, no public page, not the admin; one new empty-allowed column and nothing else."""

import logging
from datetime import date
from pathlib import Path

import pytest

from apps.accounts import services
from apps.accounts.migrations import __path__ as migrations_path
from apps.accounts.models import User
from apps.accounts.tests.test_age import post

ROOT = Path(__file__).resolve().parents[3]


@pytest.mark.django_db
def test_the_date_is_in_the_persons_own_export_and_nothing_is_logged(
    client, invited, code_sent, caplog
):
    caplog.set_level(logging.DEBUG)
    response = post(client, invited, date(1987, 7, 3))
    client.post(response["Location"], {"code": code_sent()})
    user = User.objects.get(email=invited)
    assert services.export_data(user)["account"]["date_of_birth"] == "1987-07-03"
    assert "1987" not in caplog.text and "07-03" not in caplog.text
    assert "birth" not in caplog.text.lower()


@pytest.mark.django_db
def test_an_export_of_an_old_account_says_no_date(member):
    assert services.export_data(member)["account"]["date_of_birth"] is None


def test_no_page_or_other_app_draws_the_date():
    """Only the sign-up form, its boxes and the age rules (and the quests rule that reads them) name the field; no template outside accounts does."""
    apps = ROOT / "apps"

    def named_in(pattern, allowed):
        found = []
        for path in apps.rglob(pattern):
            rel = path.relative_to(apps)
            if rel.parts[0] in allowed or "tests" in rel.parts or "migrations" in rel.parts:
                continue
            if "birth_date" in path.read_text(encoding="utf-8"):
                found.append(rel.as_posix())
        return found

    assert named_in("*.html", {"accounts"}) == []
    assert named_in("*.py", {"accounts"}) == []


def test_the_admin_does_not_show_the_date():
    from apps.accounts.admin import UserAdmin  # noqa: PLC0415

    shown = {name for _title, opts in UserAdmin.fieldsets for name in opts["fields"]}
    assert "birth_date" not in shown | set(UserAdmin.readonly_fields) | set(UserAdmin.list_display)


# --- The migration is additive ------------------------------------------------------------------------


def test_the_migration_only_adds_one_empty_allowed_column():
    source = (Path(migrations_path[0]) / "0006_birth_date.py").read_text(encoding="utf-8")
    assert source.count("migrations.AddField") == 1
    assert "null=True" in source and "blank=True" in source
    for forbidden in (
        "RemoveField",
        "AlterField",
        "DeleteModel",
        "RunPython",
        "RunSQL",
        "RenameField",
    ):
        assert forbidden not in source


@pytest.mark.django_db
def test_a_user_made_without_a_date_is_still_valid():
    user = User.objects.create_user("old@example.com")
    user.refresh_from_db()
    assert user.birth_date is None
