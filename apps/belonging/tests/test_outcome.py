"""The number a team reports for a finished day (SO2): owners, admins and coordinators of the nonprofit record it once the day has ended; staff look but do not change; another organisation's address and a visitor get what every manage page gives; the label is words only and the number is in range; and it is shown as the team's report."""

import pytest
from django.urls import reverse

from apps.belonging import outcomes
from apps.belonging.models import DayOutcome
from apps.orgs.services import RuleError

from .conftest import make_day

pytestmark = pytest.mark.django_db


@pytest.fixture
def ended(org, clock):
    from datetime import timedelta  # noqa: PLC0415

    return make_day(
        org, starts_at=clock.now - timedelta(days=1), ends_at=clock.now - timedelta(hours=20)
    )


def address(org, day):
    return reverse("belonging:outcome", kwargs={"org": org.slug, "pk": day.pk})


def test_the_page_is_a_404_while_recaps_are_off(client, owner, org, ended):
    client.force_login(owner)
    assert client.get(address(org, ended)).status_code == 404


def test_a_visitor_is_sent_to_log_in(client, recaps_on, org, ended):
    response = client.get(address(org, ended))
    assert response.status_code == 302 and reverse("accounts:login") in response["Location"]


def test_another_organisations_people_and_strangers_get_a_404(
    client, recaps_on, org, ended, other_org, stranger
):
    other_owner = other_org.memberships.get(role="owner").user
    for person in (other_owner, stranger):
        client.force_login(person)
        assert client.get(address(org, ended)).status_code == 404
        assert client.post(address(org, ended), {"count": "5", "what": "meals"}).status_code == 404
    assert not DayOutcome.objects.exists()


@pytest.mark.parametrize("role", ["owner", "admin", "coordinator"])
def test_the_people_who_run_days_record_the_number(client, recaps_on, org, ended, role, request):
    person = request.getfixturevalue(
        {"owner": "owner", "admin": "admin_user", "coordinator": "coordinator"}[role]
    )
    client.force_login(person)
    page = client.get(address(org, ended)).content.decode()
    assert "What the day came to" in page and "Better Volunteer does not check it" in page
    done = client.post(
        address(org, ended), {"count": "600", "what": " meals   packed "}, follow=True
    )
    row = DayOutcome.objects.get()
    assert (row.count, row.what, row.recorded_by) == (600, "meals packed", person)
    assert "Saved. Volunteers see it in their recap." in done.content.decode()
    client.post(address(org, ended), {"count": "650", "what": "meals packed"})
    assert DayOutcome.objects.get().count == 650  # one number for a day: a second save changes it


def test_staff_can_look_but_not_change(client, recaps_on, org, ended, staff_user):
    client.force_login(staff_user)
    assert client.get(address(org, ended)).status_code == 200
    assert client.post(address(org, ended), {"count": "5", "what": "meals"}).status_code == 403
    assert not DayOutcome.objects.exists()


def test_a_day_that_has_not_ended_takes_no_number(client, recaps_on, owner, org, clock):
    from datetime import timedelta  # noqa: PLC0415

    running = make_day(
        org, starts_at=clock.now - timedelta(hours=1), ends_at=clock.now + timedelta(hours=2)
    )
    client.force_login(owner)
    assert (
        "You can add this once the day has ended."
        in client.get(address(org, running)).content.decode()
    )
    client.post(address(org, running), {"count": "5", "what": "meals"})
    assert not DayOutcome.objects.exists()


@pytest.mark.parametrize(
    ("count", "what", "words"),
    [
        ("0", "meals", "The number is between 1 and 1000000."),
        ("1000001", "meals", "The number is between 1 and 1000000."),
        ("six", "meals", "Enter the number with digits only."),
        ("5", "   ", "Say what the number counts"),
        ("5", "x" * 61, "at most 60 characters"),
        ("5", "see https://example.com", "a web address cannot go here"),
        ("5", "see www.example.com", "a web address cannot go here"),
    ],
)
def test_the_number_and_the_label_are_checked(
    client, recaps_on, owner, org, ended, count, what, words
):
    client.force_login(owner)
    response = client.post(address(org, ended), {"count": count, "what": what}, follow=True)
    assert words in response.content.decode()
    assert not DayOutcome.objects.exists()


def test_the_number_can_be_taken_away(client, recaps_on, owner, org, ended):
    DayOutcome.objects.create(event=ended, count=7, what="trees planted")
    client.force_login(owner)
    client.post(address(org, ended), {"remove": "1"})
    assert not DayOutcome.objects.exists()


def test_a_business_cannot_record_a_number(recaps_on, org, ended):
    business = type(org).objects.create(
        name="Cafe", slug="cafe", kind="business", country="US", status="approved"
    )
    with pytest.raises(RuleError):
        outcomes.record(None, "owner", business, ended, 5, "cups")
