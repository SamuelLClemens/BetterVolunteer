"""MS1, hiding: a member whose sending staff hid reaches no one, new messages and old ones alike; a message queued for a nonprofit waits and is neither released nor counted; showing sending again lets new messages through, and held ones stay held, as they do after a block."""

import pytest

from apps.messaging import hiding, queue, services
from apps.messaging.models import MessageReport, QueuedMessage, SendingLine
from apps.notify import kinds
from apps.notify.models import Notice

from .conftest import US_NUMBER, claim, handle


def notes_for(user):
    return Notice.objects.filter(user=user, kind=kinds.MESSAGE_RECEIVED)


@pytest.mark.django_db
def test_a_hidden_member_reaches_no_one_now_or_later(
    ann, bob, on, django_capture_on_commit_callbacks
):
    with django_capture_on_commit_callbacks(execute=True):
        first = services.send(ann, handle(bob), "sent before the hide", "US")
    assert services.inbox(bob, "US").count() == 1

    assert (
        hiding.hide(ann, staff=None, reason="harassment") == 1
    )  # the one message already sent is held
    assert services.inbox(bob, "US").count() == 0
    assert services.unread_count(bob, "US") == 0
    with pytest.raises(services.NotFound):
        services.open_message(bob, first.pk)

    with django_capture_on_commit_callbacks(execute=True):
        later = services.send(ann, handle(bob), "sent after the hide", "US")
    assert later.delivered is False
    assert services.inbox(bob, "US").count() == 0
    assert (
        services.sent(ann, "US").count() == 2
    )  # the sender's own list is unchanged: no difference to them
    assert (
        notes_for(bob).count() == 1
    )  # the notice of the first message only: nothing new for a held one


@pytest.mark.django_db
def test_a_hidden_members_nonprofit_message_waits_and_reaches_no_team(
    ann, bob, registry, on, django_capture_on_commit_callbacks
):
    claim(bob)  # an approved nonprofit whose owner is bob
    hiding.hide(ann, staff=None, reason="harassment")
    with django_capture_on_commit_callbacks(execute=True):
        queue.write(ann, "US", US_NUMBER, "Example Food Bank", "for the team", "US")

    assert services.inbox(bob, "US").count() == 0
    assert QueuedMessage.objects.filter(sender=ann, released_at__isnull=True).count() == 1
    assert (
        queue.invite("US", US_NUMBER) == "nothing"
    )  # a held message is not counted for an invitation

    hiding.show(ann, staff=None)
    with django_capture_on_commit_callbacks(execute=True):
        queue.write(ann, "US", US_NUMBER, "Example Food Bank", "again", "US")
    assert (
        services.inbox(bob, "US").count() == 2
    )  # shown again: both waiting messages reach the team


@pytest.mark.django_db
def test_hiding_settles_every_open_report_about_the_member(
    ann, bob, on, django_capture_on_commit_callbacks
):
    with django_capture_on_commit_callbacks(execute=True):
        one = services.send(ann, handle(bob), "first", "US")
        two = services.send(ann, handle(bob), "second", "US")
    assert services.report(bob, one.pk, "harassment")
    assert services.report(bob, two.pk, "harassment")
    assert hiding.open_reports().count() == 2

    assert hiding.hide_for_report(hiding.open_reports().first(), staff=None) is True
    assert hiding.open_reports().count() == 0
    assert set(MessageReport.objects.values_list("outcome", flat=True)) == {"hidden"}
    assert hiding.is_hidden(ann)
    assert services.inbox(bob, "US").count() == 0


@pytest.mark.django_db
def test_reviewing_one_report_hides_nothing(ann, bob, on, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        message = services.send(ann, handle(bob), "reviewed only", "US")
    assert services.report(bob, message.pk, "harassment")
    report = hiding.open_reports().get()

    hiding.settle(report, staff=None, outcome="reviewed")
    report.refresh_from_db()
    assert report.outcome == "reviewed"
    assert report.settled_at is not None
    assert not hiding.is_hidden(ann)
    assert services.inbox(bob, "US").count() == 1


@pytest.mark.django_db
def test_showing_again_lets_new_messages_through_and_held_ones_stay_held(
    ann, bob, on, django_capture_on_commit_callbacks
):
    with django_capture_on_commit_callbacks(execute=True):
        held = services.send(ann, handle(bob), "held", "US")
    hiding.hide(ann, staff=None, reason="harassment")
    hiding.show(ann, staff=None)
    assert not hiding.is_hidden(ann)

    with django_capture_on_commit_callbacks(execute=True):
        fresh = services.send(ann, handle(bob), "fresh", "US")
    assert fresh.delivered is True
    held.refresh_from_db()
    assert held.delivered is False
    assert [message.pk for message in services.inbox(bob, "US")] == [fresh.pk]


@pytest.mark.django_db
def test_hide_and_show_are_add_only_lines_and_repeats_add_nothing(ann):
    hiding.hide(ann, staff=None, reason="harassment")
    hiding.hide(ann, staff=None, reason="harassment")  # already hidden: no second line
    hiding.show(ann, staff=None)
    hiding.show(ann, staff=None)  # not hidden: no line
    lines = SendingLine.objects.filter(member=ann).order_by("id").values_list("hidden", flat=True)
    assert list(lines) == [True, False]


@pytest.mark.django_db
def test_the_hidden_list_names_only_the_members_hidden_now(ann, bob):
    hiding.hide(ann, staff=None)
    hiding.hide(bob, staff=None)
    hiding.show(ann, staff=None)
    assert list(hiding.hidden_members()) == [bob]
