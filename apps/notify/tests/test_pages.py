"""Notice page tests: a visitor is sent to log in, a member sees and marks only their own notices, the header shows the unread count and the email choices save per kind."""

import pytest
from django.urls import reverse

from apps.notify import services
from apps.notify.models import EmailOptOut, Notice

# Each page with the one way it is asked: a visitor is sent to log in, never shown a notice.
URLS = [
    ("notify:list", "get"),
    ("notify:read_all", "post"),
    ("notify:preferences", "get"),
    ("notify:preferences", "post"),
]


def make_notice(user, **facts):
    facts = {"org": "Example Food Bank", "count": 2, "minutes": 150, **facts}
    return services.send(user.pk, "notes_sent", key=f"claim:{facts['org']}", **facts)


@pytest.mark.parametrize("name,method", URLS)
def test_a_visitor_is_sent_to_log_in(client, name, method):
    response = getattr(client, method)(reverse(name))
    assert response.status_code == 302 and "/login/" in response["Location"]


def test_a_visitor_cannot_mark_a_notice_read(client, volunteer):
    notice = make_notice(volunteer)
    response = client.post(reverse("notify:read", kwargs={"pk": notice.pk}))
    assert response.status_code == 302 and "/login/" in response["Location"]
    notice.refresh_from_db()
    assert notice.read_at is None


def test_a_member_sees_their_own_notice_and_nobody_elses(client, volunteer, second_volunteer):
    make_notice(volunteer, org="Example Food Bank")
    make_notice(second_volunteer, org="Harbour Shelter")
    client.force_login(volunteer)
    response = client.get(reverse("notify:list"))
    page = response.content.decode()
    assert response.status_code == 200 and "Example Food Bank" in page
    assert "Harbour Shelter" not in page and second_volunteer.display_name not in page
    assert response["X-Robots-Tag"] == "noindex, nofollow"


@pytest.mark.parametrize("who", ["second_volunteer", "stranger", "owner", "staff_user"])
def test_nobody_can_mark_another_members_notice_read(client, request, volunteer, who):
    notice = make_notice(volunteer)
    client.force_login(request.getfixturevalue(who))
    response = client.post(reverse("notify:read", kwargs={"pk": notice.pk}))
    assert response.status_code == 404
    notice.refresh_from_db()
    assert notice.read_at is None


def test_a_django_staff_login_sees_only_their_own_notices(client, volunteer, django_user_model):
    boss = django_user_model.objects.create_superuser("boss@example.com")
    make_notice(volunteer)
    client.force_login(boss)
    assert "Example Food Bank" not in client.get(reverse("notify:list")).content.decode()


def test_the_owner_marks_one_notice_read_by_a_plain_post(client, volunteer):
    first, second = make_notice(volunteer, org="One"), make_notice(volunteer, org="Two")
    client.force_login(volunteer)
    assert services.unread_count(volunteer) == 2
    response = client.post(reverse("notify:read", kwargs={"pk": first.pk}))
    assert response.status_code == 302 and response["Location"] == reverse("notify:list")
    first.refresh_from_db(), second.refresh_from_db()
    assert first.read_at is not None and second.read_at is None
    assert services.unread_count(volunteer) == 1
    assert client.post(reverse("notify:read", kwargs={"pk": 999999})).status_code == 404


def test_mark_all_read_touches_only_the_members_own(client, volunteer, second_volunteer):
    make_notice(volunteer), make_notice(second_volunteer)
    client.force_login(volunteer)
    client.post(reverse("notify:read_all"))
    assert services.unread_count(volunteer) == 0 and services.unread_count(second_volunteer) == 1


def test_a_get_never_marks_anything_read(client, volunteer):
    notice = make_notice(volunteer)
    client.force_login(volunteer)
    client.get(reverse("notify:list"))
    assert client.get(reverse("notify:read", kwargs={"pk": notice.pk})).status_code == 405
    notice.refresh_from_db()
    assert notice.read_at is None


def test_the_header_menu_shows_the_unread_count_without_javascript(client, volunteer):
    client.force_login(volunteer)
    assert "account-count" not in client.get(reverse("notify:list")).content.decode()
    make_notice(volunteer, org="One"), make_notice(volunteer, org="Two")
    page = client.get(reverse("notify:list")).content.decode()
    assert page.count('class="chip account-count">') == 1  # beside Notices
    assert 'class="chip account-count" aria-hidden="true">2<' in page  # beside the name
    assert "notices not read: 2" in page
    assert "<script" not in page.replace("<script src=", "") and 'style="' not in page


def test_an_empty_list_names_the_next_step(client, volunteer):
    client.force_login(volunteer)
    page = client.get(reverse("notify:list")).content.decode()
    assert "No notices yet" in page and reverse("hours:mine") in page


def test_the_choices_page_lists_every_kind_ticked_until_turned_off(client, volunteer):
    client.force_login(volunteer)
    page = client.get(reverse("notify:preferences")).content.decode()
    for slug in ("hours_decided", "correction_decided", "notes_sent"):
        assert f'value="{slug}" checked' in page


def test_saving_the_choices_turns_the_unticked_kinds_off_and_the_notice_stays(client, volunteer):
    client.force_login(volunteer)
    response = client.post(
        reverse("notify:preferences"), {"email": ["hours_decided", "not_a_kind"]}
    )
    assert response.status_code == 302
    assert set(EmailOptOut.objects.filter(user=volunteer).values_list("kind", flat=True)) == {
        "correction_decided",
        "day_message",
        "day_reminder",
        "days_open",
        "role_update",
        "role_skill",
        "response_nudge",
        "find_digest",
        "spot_opened",
        "day_confirm",
        "notes_sent",
        "message_received",
        "connection_asked",
        "impact_digest",
        "next_day",
        "status_active",
        "status_fruit",
    }
    page = client.get(reverse("notify:preferences")).content.decode()
    assert 'value="hours_decided" checked' in page and 'value="notes_sent" checked' not in page
    client.post(
        reverse("notify:preferences"),
        {
            "email": [
                "notes_sent",
                "hours_decided",
                "correction_decided",
                "day_message",
                "day_reminder",
                "days_open",
                "role_update",
                "role_skill",
                "response_nudge",
                "find_digest",
                "spot_opened",
                "day_confirm",
                "message_received",
                "connection_asked",
                "impact_digest",
                "next_day",
                "status_active",
                "status_fruit",
            ]
        },
    )
    assert EmailOptOut.objects.count() == 0
    make_notice(volunteer)
    assert Notice.objects.filter(user=volunteer).count() == 1  # a choice never removes a notice


def test_one_members_choices_never_change_another_members(client, volunteer, second_volunteer):
    client.force_login(second_volunteer)
    client.post(reverse("notify:preferences"), {"email": []})
    assert not EmailOptOut.objects.filter(user=volunteer).exists()
    assert (
        EmailOptOut.objects.filter(user=second_volunteer).count() == 18
    )  # PV1b added connection_asked, IM1 impact_digest, S2 two status kinds, V2 next_day


def test_a_notice_of_a_kind_that_no_longer_exists_is_listed_without_words(client, volunteer):
    Notice.objects.create(user=volunteer, kind="retired_kind", facts={"x": 1})
    client.force_login(volunteer)
    response = client.get(reverse("notify:list"))
    assert response.status_code == 200 and "A notice" in response.content.decode()


def test_the_page_lists_the_newest_few_only(client, volunteer, monkeypatch):
    from apps.notify import services as svc
    from apps.notify.limits import Limits

    monkeypatch.setattr(svc, "limits", lambda: Limits(40, 100, 2))
    for name in ("A", "B", "C"):
        make_notice(volunteer, org=f"Org {name}")
    client.force_login(volunteer)
    page = client.get(reverse("notify:list")).content.decode()
    assert "Org C" in page and "Org B" in page and "Org A" not in page
