"""The rules of the day chat (SO2): only people signed up take part; a message is one line of plain words with no web address and a limit an hour; a member never reads what someone they blocked wrote, what a member staff hid wrote, or what staff hid; the author still sees their own; a report once per member and message; and a minor never sees an adult's message and no adult sees a minor's, in both directions, with no count that adds the other side up (the minors switch is on in these tests so that both age classes are in the room)."""

import pytest

from apps.audience import services as audience
from apps.belonging import chat, config
from apps.belonging.models import ChatMessage, ChatReport
from apps.messaging import hiding
from apps.messaging.models import Block
from apps.orgs.services import RuleError

from .conftest import connect, join_day, make_day, minor

pytestmark = pytest.mark.django_db


@pytest.fixture
def room(chat_on, clock, day, volunteer, second_volunteer):
    """Vera and Walt are signed up for a day that is running now; the chat is open."""
    join_day(day, volunteer, second_volunteer)
    return day


def said(user, day):
    return [row.body for row in chat.visible(user, day)]


def test_only_people_signed_up_take_part(
    chat_on, clock, day, volunteer, second_volunteer, stranger
):
    assert chat.state_for(volunteer, day).state == chat.OPEN
    assert chat.state_for(second_volunteer, day) is None  # not signed up
    assert chat.state_for(stranger, day) is None
    join_day(day, second_volunteer)
    assert chat.state_for(second_volunteer, day).state == chat.OPEN


def test_the_chat_is_off_with_its_switch_and_costs_no_query(
    clock, day, volunteer, django_assert_num_queries
):
    with django_assert_num_queries(0):
        assert chat.state_for(volunteer, day) is None


def test_a_message_is_one_line_of_plain_words(room, volunteer):
    row = chat.post(volunteer, room, "  Hello   there\nfriends  ")
    assert row.body == "Hello there friends"
    for text in ("", "   ", None):
        with pytest.raises(RuleError, match="Write a message first"):
            chat.post(volunteer, room, text)
    with pytest.raises(RuleError, match="at most 500 characters"):
        chat.post(volunteer, room, "x" * 501)


@pytest.mark.parametrize(
    "text",
    [
        "see http://example.org",
        "go to www.example.net",
        "bit.ly/abc",
        "visit example.com now",
        "sub.site.org",
    ],
)
def test_a_web_address_is_refused(room, volunteer, text):
    with pytest.raises(RuleError, match="Links cannot be posted"):
        chat.post(volunteer, room, text)
    assert not ChatMessage.objects.exists()


def test_a_web_address_is_accepted_when_the_number_allows_it(room, volunteer, monkeypatch):
    monkeypatch.setattr(config, "links_allowed", lambda: True)
    assert chat.post(volunteer, room, "see example.com")


def test_words_that_only_look_like_an_address_are_fine(room, volunteer):
    assert chat.post(volunteer, room, "Meet at 9. Bring gloves, Dr. Smith will lead.")


def test_the_hourly_limit_holds_and_lifts(chat_on, clock, org, volunteer, monkeypatch):
    from datetime import timedelta  # noqa: PLC0415

    monkeypatch.setattr(config, "max_per_hour", lambda: 3)
    long_day = make_day(
        org, starts_at=clock.now - timedelta(hours=2), ends_at=clock.now + timedelta(hours=6)
    )
    join_day(long_day, volunteer)
    for number in range(3):
        chat.post(volunteer, long_day, f"message {number}", now=clock.now)
    with pytest.raises(RuleError, match="written a lot in the last hour"):
        chat.post(volunteer, long_day, "one more", now=clock.now)
    assert chat.post(volunteer, long_day, "one more", now=clock.now + timedelta(hours=1, seconds=1))


def test_everyone_signed_up_reads_what_others_wrote(room, volunteer, second_volunteer):
    chat.post(volunteer, room, "from Vera")
    chat.post(second_volunteer, room, "from Walt")
    assert said(volunteer, room) == said(second_volunteer, room) == ["from Vera", "from Walt"]


def test_only_the_newest_messages_are_shown_oldest_first(room, volunteer, monkeypatch):
    monkeypatch.setattr(config, "show_last", lambda: 3)
    monkeypatch.setattr(config, "max_per_hour", lambda: 99)
    for number in range(5):
        chat.post(volunteer, room, f"message {number}")
    assert said(volunteer, room) == ["message 2", "message 3", "message 4"]


def test_a_block_hides_the_blockers_view_only_and_ends_a_connection(
    room, volunteer, second_volunteer
):
    connect(volunteer, second_volunteer)
    row = chat.post(volunteer, room, "from Vera")
    chat.post(second_volunteer, room, "from Walt")
    assert chat.block(second_volunteer, room, row.pk) is True
    assert said(second_volunteer, room) == ["from Walt"]  # Walt no longer reads Vera
    assert said(volunteer, room) == [
        "from Vera",
        "from Walt",
    ]  # Vera is told nothing and still reads Walt
    assert not audience.relation(second_volunteer, volunteer.pk).connected
    assert Block.objects.filter(blocker=second_volunteer, blocked=volunteer).count() == 1


def test_a_member_whose_sending_staff_hid_is_read_by_nobody_but_themselves(
    room, volunteer, second_volunteer, staff_user
):
    chat.post(volunteer, room, "from Vera")
    hiding.hide(volunteer, staff_user)
    chat.post(volunteer, room, "after the hide")  # still allowed: the person is told nothing
    assert said(second_volunteer, room) == []
    assert said(volunteer, room) == ["from Vera", "after the hide"]
    hiding.show(volunteer, staff_user)
    assert said(second_volunteer, room) == ["from Vera", "after the hide"]


def test_a_message_staff_hid_is_hidden_from_others_but_not_from_its_author(
    room, volunteer, second_volunteer, clock
):
    row = chat.post(volunteer, room, "from Vera")
    ChatMessage.objects.filter(pk=row.pk).update(hidden_at=clock.now)
    assert said(second_volunteer, room) == [] and said(volunteer, room) == ["from Vera"]


def test_a_report_is_recorded_once_and_never_for_your_own_message(
    room, volunteer, second_volunteer
):
    row = chat.post(volunteer, room, "from Vera")
    assert chat.report(second_volunteer, room, row.pk, "unkind") is True
    assert chat.report(second_volunteer, room, row.pk, "spam") is False  # a repeat changes nothing
    assert ChatReport.objects.get().reason == "unkind"
    with pytest.raises(RuleError, match="cannot do this"):
        chat.report(volunteer, room, row.pk, "unkind")
    with pytest.raises(RuleError, match="Choose a reason"):
        chat.report(second_volunteer, room, row.pk, "made up")
    with pytest.raises(RuleError, match="cannot do this"):
        chat.report(second_volunteer, room, row.pk + 99, "unkind")


# --- Adults and minors ---------------------------------------------------------------------------


@pytest.fixture
def mixed(room, clock, third, fourth, volunteer, second_volunteer, monkeypatch):
    """Two adults (Vera, Walt) and two minors (Xena, Yara) in one chat, with the minors switch on so that the age classes meet."""
    monkeypatch.setattr(config, "minors_enabled", lambda: True)
    monkeypatch.setattr(config, "max_per_hour", lambda: 99)
    minor(monkeypatch, third, fourth)
    join_day(room, third, fourth)
    chat.post(volunteer, room, "adult-note-zebra from Vera")
    chat.post(second_volunteer, room, "adult-note-zebra from Walt")
    chat.post(third, room, "teen-note-giraffe from Xena")
    chat.post(fourth, room, "teen-note-giraffe from Yara")
    return room


def test_a_minor_never_sees_an_adults_message_and_an_adult_never_sees_a_minors(
    mixed, volunteer, second_volunteer, third, fourth
):
    for adult in (volunteer, second_volunteer):
        seen = said(adult, mixed)
        assert seen == ["adult-note-zebra from Vera", "adult-note-zebra from Walt"]
        assert not any("giraffe" in text for text in seen)
    for teen, other in ((third, "Yara"), (fourth, "Xena")):
        seen = said(teen, mixed)
        assert len(seen) == 2 and all("giraffe" in text for text in seen)
        assert not any("zebra" in text for text in seen)
        assert any(other in text for text in seen)


def test_nothing_of_the_other_age_class_can_be_reported_or_blocked(mixed, volunteer, third):
    adult_row = ChatMessage.objects.get(body__contains="zebra from Vera")
    teen_row = ChatMessage.objects.get(body__contains="giraffe from Xena")
    for user, row in ((third, adult_row), (volunteer, teen_row)):
        with pytest.raises(RuleError, match="cannot do this"):
            chat.report(user, mixed, row.pk, "unkind")
        with pytest.raises(RuleError, match="cannot do this"):
            chat.block(user, mixed, row.pk)
    assert not ChatReport.objects.exists() and not Block.objects.exists()


def test_a_minor_is_refused_the_chat_while_the_minors_switch_is_off(room, third, monkeypatch):
    minor(monkeypatch, third)
    join_day(room, third)
    assert chat.state_for(third, room) is None  # no chat, so there is nothing of an adult to see
