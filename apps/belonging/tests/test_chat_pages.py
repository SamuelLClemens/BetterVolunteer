"""The chat pages (SO2): a 404 to everyone who may not be in the chat (switch off, a minor, not signed up) and a login for a visitor; the page in each state of the window (early, open, read only, closed); a message that is posted, escaped, or refused and kept in the box; report and block as plain POSTs; and the part of the day's page that leads to the chat."""

from datetime import timedelta

import pytest
from django.test import RequestFactory
from django.urls import reverse

from apps.belonging import chat
from apps.belonging.models import ChatMessage, ChatReport
from apps.belonging.templatetags import belonging_parts
from apps.messaging.models import Block

from .conftest import join_day, make_day, minor

pytestmark = pytest.mark.django_db


def url(name, **kwargs):
    return reverse(f"belonging:{name}", kwargs=kwargs)


@pytest.fixture
def room(chat_on, clock, day, volunteer, second_volunteer):
    join_day(day, volunteer, second_volunteer)
    return day


def open_page(client, user, day):
    client.force_login(user)
    return client.get(url("chat", event=day.pk))


def test_every_address_is_a_404_while_chat_is_off(client, clock, day, volunteer):
    client.force_login(volunteer)
    assert client.get(url("chat", event=day.pk)).status_code == 404
    assert (
        client.post(url("chat_report", event=day.pk, message=1), {"reason": "spam"}).status_code
        == 404
    )
    assert client.post(url("chat_block", event=day.pk, message=1)).status_code == 404


def test_a_visitor_is_sent_to_log_in(client, room):
    response = client.get(url("chat", event=room.pk))
    assert response.status_code == 302 and reverse("accounts:login") in response["Location"]


def test_somebody_not_signed_up_and_a_minor_get_a_404_everywhere(client, room, third, monkeypatch):
    row = ChatMessage.objects.create(event=room, author=room.signups.first().user, body="hello")
    client.force_login(third)
    assert client.get(url("chat", event=room.pk)).status_code == 404
    assert client.post(url("chat", event=room.pk), {"body": "hi"}).status_code == 404
    assert (
        client.post(
            url("chat_report", event=room.pk, message=row.pk), {"reason": "spam"}
        ).status_code
        == 404
    )
    assert client.post(url("chat_block", event=room.pk, message=row.pk)).status_code == 404
    minor(monkeypatch, room.signups.first().user)  # a signed-up member who is a minor, minors off
    client.force_login(room.signups.first().user)
    assert client.get(url("chat", event=room.pk)).status_code == 404
    assert ChatMessage.objects.count() == 1


def test_the_open_page_has_the_box_and_is_private(client, room, volunteer):
    response = open_page(client, volunteer, room)
    page = response.content.decode()
    assert response.status_code == 200 and "<textarea" in page and "No messages yet." in page
    assert (
        response["X-Robots-Tag"] == "noindex, nofollow" and "no-store" in response["Cache-Control"]
    )


def test_a_post_comes_back_to_the_page_and_is_shown_with_its_author(
    client, room, volunteer, second_volunteer
):
    client.force_login(volunteer)
    sent = client.post(url("chat", event=room.pk), {"body": "See you at nine"})
    assert sent.status_code == 302 and sent["Location"] == url("chat", event=room.pk)
    client.force_login(second_volunteer)
    page = client.get(url("chat", event=room.pk)).content.decode()
    assert "See you at nine" in page and "Vera" in page
    assert "Report or block" in page  # on Vera's message, for Walt
    client.force_login(volunteer)
    assert (
        "Report or block" not in client.get(url("chat", event=room.pk)).content.decode()
    )  # never on your own


def test_a_refused_message_is_kept_in_the_box(client, room, volunteer):
    client.force_login(volunteer)
    response = client.post(url("chat", event=room.pk), {"body": "my phone is on example.com"})
    page = response.content.decode()
    assert response.status_code == 200 and "Links cannot be posted here." in page
    assert "my phone is on example.com" in page and not ChatMessage.objects.exists()


def test_the_text_of_a_message_is_escaped(client, room, volunteer):
    ChatMessage.objects.create(event=room, author=volunteer, body="<script>alert(1)</script>")
    page = open_page(client, volunteer, room).content.decode()
    assert "<script>alert(1)</script>" not in page and "&lt;script&gt;" in page


def test_the_early_page_says_when_it_opens_and_has_no_box(client, chat_on, clock, org, volunteer):
    soon = make_day(org, starts_at=clock.now + timedelta(days=5))
    join_day(soon, volunteer)
    page = open_page(client, volunteer, soon).content.decode()
    assert "The chat opens on" in page and "<textarea" not in page
    assert client.post(url("chat", event=soon.pk), {"body": "hi"}, follow=True).status_code == 200
    assert not ChatMessage.objects.exists()


def test_after_the_day_ends_the_page_is_read_only(client, room, clock, volunteer):
    ChatMessage.objects.create(event=room, author=volunteer, body="from the day")
    clock.advance(hours=2)  # the day ended an hour ago
    page = open_page(client, volunteer, room).content.decode()
    assert (
        "from the day" in page and "you can read but not write" in page and "<textarea" not in page
    )
    assert client.post(url("chat", event=room.pk), {"body": "too late"}).status_code == 200
    assert ChatMessage.objects.count() == 1


def test_a_closed_chat_says_so_and_shows_no_message(client, room, clock, volunteer):
    ChatMessage.objects.create(event=room, author=volunteer, body="from the day")
    clock.advance(hours=1 + 72)
    page = open_page(client, volunteer, room).content.decode()
    assert "This chat has closed." in page and "from the day" not in page


def test_report_and_block_are_plain_posts_with_one_thanks(
    client, room, volunteer, second_volunteer
):
    row = ChatMessage.objects.create(event=room, author=volunteer, body="from Vera")
    client.force_login(second_volunteer)
    address = url("chat_report", event=room.pk, message=row.pk)
    assert client.get(address).status_code == 405
    first = client.post(address, {"reason": "unkind"}, follow=True)
    again = client.post(address, {"reason": "unkind"}, follow=True)
    for response in (first, again):
        assert "Thank you. Our team will look at it." in response.content.decode()
    assert ChatReport.objects.count() == 1
    done = client.post(url("chat_block", event=room.pk, message=row.pk), follow=True)
    assert "You will not see their messages, and they are not told." in done.content.decode()
    assert Block.objects.filter(blocker=second_volunteer, blocked=volunteer).exists()
    assert "from Vera" not in client.get(url("chat", event=room.pk)).content.decode()


def test_report_and_block_need_a_chat_that_can_be_read(
    client, room, clock, volunteer, second_volunteer
):
    row = ChatMessage.objects.create(event=room, author=volunteer, body="from Vera")
    clock.advance(hours=1 + 72)  # closed
    client.force_login(second_volunteer)
    assert (
        client.post(
            url("chat_report", event=room.pk, message=row.pk), {"reason": "spam"}
        ).status_code
        == 404
    )
    assert client.post(url("chat_block", event=room.pk, message=row.pk)).status_code == 404


def test_the_days_page_leads_to_the_chat_for_the_people_signed_up_only(
    client, room, volunteer, stranger
):
    client.force_login(volunteer)
    page = client.get(reverse("events:detail", kwargs={"pk": room.pk})).content.decode()
    assert (
        "The chat for this day is open to the people signed up." in page
        and "Open the day chat" in page
    )
    client.force_login(stranger)
    assert (
        "day chat"
        not in client.get(reverse("events:detail", kwargs={"pk": room.pk})).content.decode().lower()
    )


def test_the_days_page_names_when_a_chat_opens_and_says_nothing_once_it_closed(
    client, chat_on, clock, org, volunteer
):
    later = make_day(org, starts_at=clock.now + timedelta(days=5))
    join_day(later, volunteer)
    client.force_login(volunteer)
    assert (
        "The chat for this day opens on"
        in client.get(reverse("events:detail", kwargs={"pk": later.pk})).content.decode()
    )
    clock.advance(days=20)
    assert (
        "day chat"
        not in client.get(reverse("events:detail", kwargs={"pk": later.pk}))
        .content.decode()
        .lower()
    )


def test_the_panel_asks_nothing_while_every_switch_is_off(
    db, django_assert_num_queries, day, volunteer
):
    request = RequestFactory().get("/")
    request.user = volunteer
    with django_assert_num_queries(0):
        assert belonging_parts.belonging_panel({"request": request}, day) == {"show": False}
        assert belonging_parts.belonging_styles() == ""
    assert chat.offered(day)
