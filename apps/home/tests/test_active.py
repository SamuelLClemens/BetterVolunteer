"""Active on member home (G2): "N h to Active" while under 8 verified hours in the last 365 days, "Active" from then on, for the signed-in person only."""

from django.utils import timezone

from apps.levels.tests.test_active import EIGHT, log

from .conftest import give_hours

HOME = "/en/home/"


def test_a_new_member_sees_eight_hours_to_active(client, volunteer):
    client.force_login(volunteer)
    html = client.get(HOME).content.decode()
    assert '<span class="chip chip-idle"><bdi>8 h</bdi> to Active</span>' in html
    assert "chip-active" not in html


def test_the_time_to_active_counts_down_with_verified_hours_in_the_window(client, volunteer, org):
    log(volunteer, org, 150, days_ago=3)
    client.force_login(volunteer)
    assert "<bdi>5 h 30 min</bdi> to Active" in client.get(HOME).content.decode()


def test_waiting_and_old_hours_do_not_shorten_it(client, volunteer, org):
    give_hours(volunteer, org, 8, status="pending")
    log(volunteer, org, EIGHT, days_ago=370)
    client.force_login(volunteer)
    assert "<bdi>8 h</bdi> to Active" in client.get(HOME).content.decode()


def test_eight_verified_hours_make_the_home_say_active(client, volunteer, org):
    log(volunteer, org, EIGHT, days_ago=1)
    client.force_login(volunteer)
    html = client.get(HOME).content.decode()
    assert '<span class="chip chip-active">' in html and "to Active" not in html


def test_home_shows_each_member_their_own_status(client, volunteer, second_volunteer, org):
    give_hours(volunteer, org, 12)
    client.force_login(second_volunteer)
    assert "to Active" in client.get(HOME).content.decode()
    client.force_login(volunteer)
    assert "to Active" not in client.get(HOME).content.decode()


def test_the_active_status_costs_no_extra_query(
    client, volunteer, org, django_assert_max_num_queries
):
    give_hours(volunteer, org, 12)
    client.force_login(volunteer)
    client.get(HOME)  # warm the caches
    # 14 queries before GM1's quests card; the card adds two (the verified hours and the first steps); one to spare as before
    with django_assert_max_num_queries(17):
        assert client.get(HOME).status_code == 200
    assert timezone.localdate()
