"""Response accountability (slice N1): a volunteer applies and the team sees it, the nudge fires on a stubbed clock, the median is measured from timestamps, the badge is off, access, withdrawal and additive migrations."""

from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.events import messaging, roles
from apps.events import services as days
from apps.events.models import RoleEntry, SignUp
from apps.notify import services as notices
from apps.notify.models import Notice
from apps.orgs.models import Membership
from apps.orgs.services import membership_by_slug
from apps.responses import config, nudge, services
from apps.responses.kinds import RESPONSE_NUDGE
from apps.responses.models import Intake

from .conftest import admin_user, answered_in, make_day, make_user, with_settings  # noqa: F401

pytestmark = pytest.mark.django_db


def inbox_url(org):
    return reverse("responses:inbox", kwargs={"org": org.slug})


def open_page(client, user, org):
    client.force_login(user)
    return client.get(inbox_url(org))


def test_a_volunteer_applies_and_the_team_sees_it_in_the_inbox(client, org, owner, volunteer):
    day = make_day(org)
    days.join(volunteer, day)  # the real sign-up path
    row = Intake.objects.get(user=volunteer)
    assert (row.org, row.event, row.kind, row.response) == (org, day, "signup", "")
    page = open_page(client, owner, org)
    assert page.status_code == 200 and "Pantry shift" in page.content.decode()
    assert list(page.context["rows"]) == [row]


def test_only_the_own_team_reaches_the_inbox(
    client, org, rival, owner, staff_user, volunteer, stranger
):
    assert client.get(inbox_url(org)).status_code == 302
    rival_owner = Membership.objects.get(org=rival, role="owner").user
    for outsider in (stranger, volunteer, rival_owner):
        assert open_page(client, outsider, org).status_code == 404
    assert open_page(client, staff_user, org).status_code == 200


def test_mark_seen_answers_a_signup_and_staff_cannot(client, org, owner, staff_user, volunteer):
    days.join(volunteer, make_day(org))
    row = Intake.objects.get()
    url = reverse("responses:seen", kwargs={"org": org.slug, "pk": row.pk})
    client.force_login(staff_user)
    client.post(url)
    row.refresh_from_db()
    assert row.response == ""  # staff may read, not answer
    client.force_login(owner)
    assert client.post(url).status_code == 302
    row.refresh_from_db()
    assert (row.response, row.responded_by) == ("seen", owner) and row.responded_at
    assert list(open_page(client, owner, org).context["rows"]) == []


def test_another_nonprofit_cannot_answer_a_request(client, org, rival, volunteer):
    days.join(volunteer, make_day(org))
    row = Intake.objects.get()
    rival_owner = Membership.objects.get(org=rival, role="owner").user
    client.force_login(rival_owner)
    url = reverse("responses:seen", kwargs={"org": rival.slug, "pk": row.pk})
    assert client.post(url).status_code == 404  # the row is not the rival's


def test_the_nudge_fires_on_a_stubbed_clock_once(
    org,
    owner,
    admin_user,  # noqa: F811
    coordinator,
    staff_user,
    volunteer,  # noqa: F811
):
    days.join(volunteer, make_day(org, starts_at=timezone.now() + timedelta(days=20)))
    start = Intake.objects.get().created_at
    assert nudge.send(now=start + timedelta(days=2, hours=23)) == (0, 0)  # not yet
    assert nudge.send(now=start + timedelta(days=3)) == (
        1,
        3,
    )  # owner, admin and coordinator, not staff
    assert nudge.send(now=start + timedelta(days=4)) == (0, 0)  # each request once
    kept = Notice.objects.filter(kind=RESPONSE_NUDGE)
    assert {n.user for n in kept} == {owner, admin_user, coordinator}
    shown = notices.show(kept.first())
    assert "1 volunteer is waiting" in shown.title and shown.url == inbox_url(org)


def test_an_answered_or_withdrawn_request_is_not_nudged(org, owner, volunteer, second_volunteer):
    day = make_day(org, starts_at=timezone.now() + timedelta(days=20))
    days.join(volunteer, day)
    days.join(second_volunteer, day)
    services.answered(volunteer, day, "seen")
    days.leave(second_volunteer, day)
    assert nudge.send(now=timezone.now() + timedelta(days=10)) == (0, 0)


def test_the_nudge_can_be_switched_off(monkeypatch, org, owner, volunteer):
    days.join(volunteer, make_day(org, starts_at=timezone.now() + timedelta(days=20)))
    with_settings(monkeypatch, nudge_enabled=False)
    assert nudge.send(now=timezone.now() + timedelta(days=10)) == (0, 0)


def test_the_median_is_measured_from_real_timestamps(org, volunteer, second_volunteer, stranger):
    day = make_day(org)
    answered_in(org, day, [volunteer, second_volunteer, stranger], [1, 2, 10])
    found = services.measure(org)
    assert found.count == 3 and found.seconds == 2 * 3600  # median, not mean (4.3 hours)
    assert services.words(found.seconds) == "2 hours"


def test_withdrawn_and_old_answers_do_not_count(org, volunteer, second_volunteer, stranger):
    day = make_day(org)
    answered_in(org, day, [volunteer], [1])
    answered_in(org, day, [second_volunteer], [500], response="withdrawn")
    Intake.objects.create(
        org=org,
        event=day,
        user=stranger,
        kind="signup",
        created_at=timezone.now() - timedelta(days=200),
        response="seen",
        responded_at=timezone.now() - timedelta(days=100),
    )  # answered outside the 90-day window
    assert services.measure(org).count == 1


def test_the_team_sees_its_median_only_from_enough_answers(
    client, org, owner, volunteer, second_volunteer, stranger
):
    day = make_day(org)
    answered_in(org, day, [volunteer, second_volunteer], [1, 3])
    assert open_page(client, owner, org).context["median"] is None
    answered_in(org, day, [stranger], [2])
    assert open_page(client, owner, org).context["median"] == "2 hours"


def test_a_role_request_is_one_request_and_deciding_answers_it(org, owner, volunteer):
    day = make_day(org)
    runner = membership_by_slug(owner, org.slug)
    role = roles.add_role(runner, day, {"name": "Visitor", "spots": 2, "mode": "approval"})
    assert roles.join_role(volunteer, day, role) == "pending"
    row = Intake.objects.get()
    assert row.kind == "role_request" and row.response == ""
    roles.decide(runner, RoleEntry.objects.get(user=volunteer), True)
    row.refresh_from_db()
    assert (row.response, row.responded_by) == ("approved", owner)
    assert SignUp.objects.filter(user=volunteer).exists()
    assert Intake.objects.count() == 1  # the sign-up the approval makes is not a second request


def test_declining_answers_it(org, owner, volunteer):
    day = make_day(org)
    runner = membership_by_slug(owner, org.slug)
    role = roles.add_role(runner, day, {"name": "Visitor", "spots": 2, "mode": "approval"})
    roles.join_role(volunteer, day, role)
    roles.decide(runner, RoleEntry.objects.get(user=volunteer), False)
    assert Intake.objects.get().response == "declined"


def test_writing_to_the_day_answers_its_open_signups(org, owner, volunteer, second_volunteer):
    day = make_day(org)
    days.join(volunteer, day)
    days.join(second_volunteer, day)
    messaging.send(membership_by_slug(owner, org.slug), day, "Welcome, see you there.")
    assert set(Intake.objects.values_list("response", flat=True)) == {"messaged"}


def test_leaving_before_an_answer_withdraws_it(org, volunteer):
    day = make_day(org)
    days.join(volunteer, day)
    days.leave(volunteer, day)
    assert Intake.objects.get().response == "withdrawn"
    assert services.measure(org).count == 0


def test_the_public_badge_is_off_in_the_shipped_file():
    assert config.settings().badge_enabled is False


def test_the_badge_shows_a_measured_median_only_when_on_and_enough(
    client, monkeypatch, org, django_user_model
):
    day = make_day(org)
    people = [make_user(django_user_model, f"p{n}") for n in range(10)]
    answered_in(org, day, people[:9], [20] * 9)
    with_settings(monkeypatch, badge_enabled=True)
    assert services.badge_line(org) is None  # 9 answers: under the floor of 10
    answered_in(org, day, people[9:], [20])
    assert services.badge_line(org) == "Usually replies within 24 hours"  # 20 hours rounds up
    assert (
        "Usually replies within 24 hours"
        in client.get(reverse("orgs:page", kwargs={"org": org.slug})).content.decode()
    )


def test_the_badge_never_shows_while_the_switch_is_off(client, org, django_user_model):
    people = [make_user(django_user_model, f"p{n}") for n in range(10)]
    answered_in(org, make_day(org), people, [2] * 10)
    assert services.badge_line(org) is None
    page = client.get(reverse("orgs:page", kwargs={"org": org.slug}))
    assert "Usually replies" not in page.content.decode()


def test_a_slow_median_reads_more_than_the_last_bucket(monkeypatch, org, django_user_model):
    people = [make_user(django_user_model, f"p{n}") for n in range(10)]
    answered_in(org, make_day(org), people, [300] * 10)
    with_settings(monkeypatch, badge_enabled=True)
    assert services.badge_line(org) == "Usually replies in more than 7 days"


def test_the_floor_of_ten_holds_whatever_the_file_says(tmp_path, monkeypatch):
    (tmp_path / "r.json").write_text(
        '{"inbox_enabled": true, "nudge_enabled": true, "nudge_after_days": 3, "window_days": 90,'
        ' "team_min_responses": 3, "badge_enabled": true, "badge_min_responses": 1, "badge_buckets": [24]}'
    )
    monkeypatch.setattr(config, "SOURCE", tmp_path / "r.json")
    config.settings.cache_clear()
    try:
        assert config.settings().badge_min_responses == 10
    finally:
        config.settings.cache_clear()
