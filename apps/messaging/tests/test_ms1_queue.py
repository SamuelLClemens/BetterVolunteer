"""MS1, the staff queue of message reports: a visitor is sent to log in; a member and staff without the right to change message reports get 403; staff with the right see the open reports and act on them with a POST."""

import pytest
from django.contrib.auth.models import Permission
from django.urls import reverse

from apps.messaging import hiding, services
from apps.messaging.models import MessageReport

from .conftest import as_member, handle


@pytest.fixture
def reviewer(db, django_user_model):
    user = django_user_model.objects.create_user(
        "reviewer@example.com", display_name="Reviewer", is_staff=True
    )
    right = Permission.objects.get(
        codename="change_messagereport", content_type__app_label="messaging"
    )
    user.user_permissions.add(right)
    return user


@pytest.fixture
def plain_staff(db, django_user_model):
    return django_user_model.objects.create_user(
        "plain@example.com", display_name="Plain", is_staff=True
    )


@pytest.fixture
def report(ann, bob, on, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        message = services.send(ann, handle(bob), "SECRET-WORDS-7731 the reported text", "US")
    assert services.report(bob, message.pk, "harassment")
    return MessageReport.objects.get(message=message)


@pytest.mark.django_db
def test_a_visitor_is_sent_to_log_in(client, report):
    response = client.get(reverse("messaging:staff"))
    assert response.status_code == 302
    assert "login" in response["Location"]
    assert "SECRET-WORDS-7731" not in response.content.decode(errors="ignore")


@pytest.mark.django_db
def test_a_member_gets_403_and_changes_nothing(client, ann, report):
    as_member(client, ann)
    assert client.get(reverse("messaging:staff")).status_code == 403
    response = client.post(reverse("messaging:staff_hide", args=[report.pk]))
    assert response.status_code == 403
    assert not hiding.is_hidden(ann)


@pytest.mark.django_db
def test_staff_without_the_right_get_403_and_change_nothing(client, plain_staff, ann, report):
    client.force_login(plain_staff)
    assert client.get(reverse("messaging:staff")).status_code == 403
    assert client.post(reverse("messaging:staff_hide", args=[report.pk])).status_code == 403
    assert not hiding.is_hidden(ann)
    assert hiding.open_reports().count() == 1


@pytest.mark.django_db
def test_staff_with_the_right_see_the_open_report_never_cached_or_indexed(client, reviewer, report):
    client.force_login(reviewer)
    response = client.get(reverse("messaging:staff"))
    assert response.status_code == 200
    body = response.content.decode()
    assert "SECRET-WORDS-7731" in body
    assert "Hide this member" in body
    assert "noindex" in response["X-Robots-Tag"]
    assert "no-store" in response["Cache-Control"]


@pytest.mark.django_db
def test_an_empty_queue_says_so(client, reviewer):
    client.force_login(reviewer)
    response = client.get(reverse("messaging:staff"))
    assert "No open reports." in response.content.decode()


@pytest.mark.django_db
def test_hide_post_hides_the_sender_and_settles_the_report(client, reviewer, ann, report):
    client.force_login(reviewer)
    response = client.post(reverse("messaging:staff_hide", args=[report.pk]))
    assert response.status_code == 302
    assert hiding.is_hidden(ann)
    report.refresh_from_db()
    assert report.outcome == "hidden"
    assert report.settled_at is not None
    assert report.settled_by == reviewer


@pytest.mark.django_db
def test_review_post_settles_one_report_and_hides_nothing(client, reviewer, ann, report):
    client.force_login(reviewer)
    assert client.post(reverse("messaging:staff_review", args=[report.pk])).status_code == 302
    report.refresh_from_db()
    assert report.outcome == "reviewed"
    assert not hiding.is_hidden(ann)


@pytest.mark.django_db
def test_show_post_lets_a_hidden_member_write_again(client, reviewer, ann, bob, report):
    client.force_login(reviewer)
    client.post(reverse("messaging:staff_hide", args=[report.pk]))
    page = client.get(reverse("messaging:staff")).content.decode()
    assert "Show sending again" in page

    assert client.post(reverse("messaging:staff_show", args=[ann.pk])).status_code == 302
    assert not hiding.is_hidden(ann)


@pytest.mark.django_db
def test_actions_need_a_post_and_the_right(client, reviewer, ann, plain_staff, report):
    url = reverse("messaging:staff_hide", args=[report.pk])
    assert client.post(url).status_code == 302  # a visitor: to log in, nothing changed
    as_member(client, ann)
    assert client.post(url).status_code == 403
    client.force_login(plain_staff)
    assert client.post(url).status_code == 403
    client.force_login(reviewer)
    assert client.get(url).status_code == 405  # the action is a POST only
    assert not hiding.is_hidden(ann)
