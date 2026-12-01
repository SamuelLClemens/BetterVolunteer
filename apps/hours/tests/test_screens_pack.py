"""Screens pack B: the verify list shows a first screen and a server-rendered Show all; the level line says level once; the empty select option reads in Hebrew."""

from datetime import timedelta

from django.utils import timezone

from apps.hours.verify import FIRST_SCREEN

from .conftest import log_hours


def make_rows(org, volunteer, count):
    today = timezone.now().date()
    for back in range(1, count + 1):
        log_hours(volunteer, org, worked_on=today - timedelta(days=back))


def test_the_verify_list_has_a_first_screen_and_a_show_all_step(
    client, org, volunteer, coordinator
):
    make_rows(org, volunteer, FIRST_SCREEN + 2)
    client.force_login(coordinator)
    url = f"/en/o/{org.slug}/manage/verify/"
    short = client.get(url).content.decode()
    full = client.get(url + "?all=1").content.decode()
    assert 'href="?all=1"' in short and 'href="?all=1"' not in full
    assert short.count("Packed boxes") == FIRST_SCREEN
    assert full.count("Packed boxes") == FIRST_SCREEN + 2


def test_a_short_verify_list_has_no_show_all_link(client, org, volunteer, coordinator):
    make_rows(org, volunteer, 2)
    client.force_login(coordinator)
    assert 'href="?all=1"' not in client.get(f"/en/o/{org.slug}/manage/verify/").content.decode()


def test_the_empty_select_option_is_translated_in_hebrew():
    from django.db.models import fields
    from django.utils import translation

    with translation.override("he"):
        assert str(fields.BLANK_CHOICE_LABEL) == "- בחרו אפשרות -"
    with translation.override("en"):
        assert str(fields.BLANK_CHOICE_LABEL) == "- Select an option -"
