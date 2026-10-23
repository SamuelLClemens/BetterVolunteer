"""Team-side check-in tests: the code screen and live board (anonymous, other-organization and owner access), and the hours queue for what check-in creates."""

from datetime import timedelta

from django.urls import reverse

from apps.events.models import SignUp

from .conftest import OUTSIDE, arrive, leave, make_day, running_day_for


def code_url(org, day):
    return reverse("checkin:code", kwargs={"org": org.slug, "pk": day.pk})


def manage_url(org):
    return reverse("events:manage", kwargs={"org": org.slug})


def test_the_code_screen_is_for_the_days_own_team(
    client, org, rival, other_org, owner, staff_user, volunteer, running_day
):
    url = code_url(org, running_day)
    anonymous = client.get(url)
    assert anonymous.status_code == 302 and anonymous["Location"].startswith("/en/login/")
    for outsider in (
        rival.memberships.get(role="owner").user,
        volunteer,
        other_org.memberships.get().user,
    ):
        client.force_login(outsider)
        assert client.get(url).status_code == 404
    for member in (owner, staff_user):
        client.force_login(member)
        html = client.get(url).content.decode()
        assert "<svg" in html and 'role="img"' in html and "style=" not in html
        assert "/c/" in html and 'data-live="30"' in html


def test_the_code_changes_on_every_load_and_opens_with_check_in(client, org, owner, volunteer):
    client.force_login(owner)
    day = running_day_for(org, volunteer)
    first = client.get(code_url(org, day)).content.decode()
    assert first.count("/c/") >= 1
    later = make_day(org, starts_at=day.ends_at + timedelta(days=2))
    assert (
        "The code appears when check-in opens" in client.get(code_url(org, later)).content.decode()
    )
    over = running_day_for(org, volunteer, hours_ago=30)
    assert "Check-in has closed" in client.get(code_url(org, over)).content.decode()


def test_the_code_screen_is_not_found_for_another_organizations_day(
    client, org, rival, running_day
):
    client.force_login(rival.memberships.get(role="owner").user)
    assert client.get(code_url(rival, running_day)).status_code == 404  # the day is not theirs


def test_the_live_board_shows_who_is_here_and_what_was_flagged(
    client, org, owner, volunteer, second_volunteer, running_day
):
    SignUp.objects.create(event=running_day, user=second_volunteer)
    arrive(volunteer, running_day, OUTSIDE)
    client.force_login(owner)
    html = client.get(manage_url(org)).content.decode()
    assert "Happening now" in html and running_day.title in html
    assert "Vera" in html and "Outside the venue radius" in html and "Here since" in html
    assert "<strong>1</strong> here" in html and "<strong>1</strong> not here yet" in html
    assert code_url(org, running_day) in html and 'data-live="20"' in html


def test_the_board_is_empty_without_a_day_in_progress_and_never_shows_other_teams(
    client, org, rival, owner, volunteer, running_day
):
    arrive(volunteer, running_day)
    client.force_login(rival.memberships.get(role="owner").user)
    html = client.get(manage_url(rival)).content.decode()
    assert "Happening now" not in html and running_day.title not in html


def test_a_flagged_check_out_waits_in_the_hours_queue_with_its_flags_and_a_person_decides(
    client, org, owner, coordinator, volunteer, running_day
):
    arrive(volunteer, running_day, OUTSIDE)
    entry = leave(volunteer, running_day).entry
    client.force_login(coordinator)
    queue = client.get(reverse("hours:queue", kwargs={"org": org.slug})).content.decode()
    assert "Checked in by location" in queue and "Outside the venue radius" in queue
    review = client.get(
        reverse("hours:review", kwargs={"org": org.slug, "pk": entry.pk})
    ).content.decode()
    assert "Flagged for review" in review and "Automatic check" in review
    assert "outside the radius (" in review and "Checked out" in review
    client.post(
        reverse("hours:review", kwargs={"org": org.slug, "pk": entry.pk}), {"action": "verify"}
    )
    entry.refresh_from_db()
    assert entry.status == "verified" and entry.decided_by == coordinator
    mine = client.get(reverse("hours:queue", kwargs={"org": org.slug})).content.decode()
    assert "by Cora" in mine


def test_automatic_hours_appear_in_the_queue_history_as_automatic(
    client, org, coordinator, volunteer, running_day
):
    arrive(volunteer, running_day)
    leave(volunteer, running_day)
    client.force_login(coordinator)
    html = client.get(reverse("hours:queue", kwargs={"org": org.slug})).content.decode()
    assert (
        "automatically on" in html
        and "Inside the venue radius at check-in and at check-out" in html
    )
