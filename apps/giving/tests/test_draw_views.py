"""Prize draw pages (BZ9): 404 while the switch is off, sign-in required, Enter and Leave by POST, only the member drawn answers, the business team sees the state, a count only from 10 entries and a name only after acceptance, and the seed stays hidden until the draw."""

from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.giving import config, draw
from apps.giving.draw_models import DrawEntry

pytestmark = pytest.mark.django_db
DRAWS = reverse("giving:draws")


@pytest.fixture
def winners_on(giving_on, engine_on):
    giving_on(grants_enabled=True, winners_enabled=True)


@pytest.fixture
def prize(make_pledge, staff_member, winners_on):
    last = timezone.localdate() + timedelta(days=10)
    return make_pledge("approved", staff=staff_member, units=1, draw=True, ends_on=last)


def act(name, pk):
    return reverse(f"giving:{name}", kwargs={"pk": pk})


def test_pages_are_404_while_the_switch_is_off(client, giving_on, engine_on, members):
    (member,) = members(1)
    client.force_login(member)
    assert client.get(DRAWS).status_code == 404
    for name in ("draw_enter", "draw_leave", "draw_answer"):
        assert client.post(act(name, 1)).status_code == 404


def test_anonymous_is_sent_to_sign_in(client, prize):
    assert client.get(DRAWS).status_code == 302
    assert client.post(act("draw_enter", prize.prize_draw.pk)).status_code == 302
    assert not DrawEntry.objects.exists()


def test_member_enters_and_leaves_and_the_seed_stays_hidden(client, prize, members):
    (member,) = members(1)
    found = prize.prize_draw
    client.force_login(member)
    page = client.get(DRAWS).content.decode()
    assert prize.title in page and found.seed_commit in page and found.seed not in page
    assert client.get(act("draw_enter", found.pk)).status_code == 405
    client.post(act("draw_enter", found.pk))
    assert DrawEntry.objects.filter(member=member).count() == 1
    assert "Entries so far" not in client.get(DRAWS).content.decode()  # 1 entry: under 10
    client.post(act("draw_leave", found.pk))
    assert not DrawEntry.objects.exists()


def test_only_the_member_drawn_answers(client, prize, members):
    people = members(10)
    found = prize.prize_draw
    for person in people:
        draw.enter(person, found)
    won = draw.run(found, found.closes_at + timedelta(minutes=1))
    other = next(p for p in people if p.pk != won.member_id)
    client.force_login(other)
    client.post(act("draw_answer", won.pk), {"answer": "accept"})
    won.refresh_from_db()
    assert won.state == "offered"
    client.force_login(won.member)
    assert "You were drawn" in client.get(DRAWS).content.decode()
    answer = client.post(act("draw_answer", won.pk), {"answer": "accept"})
    assert answer.status_code == 302 and answer["Location"].endswith("#for-you")
    won.refresh_from_db()
    assert won.state == "accepted"


def test_team_sees_count_and_a_name_only_after_acceptance(client, prize, members, shop, shop_owner):
    people = members(10)
    found = prize.prize_draw
    for person in people:
        person.display_name = "Drawn Member"
        person.save(update_fields=["display_name"])
        draw.enter(person, found)
    manage = reverse("giving:manage", kwargs={"org": shop.slug})
    client.force_login(shop_owner)
    page = client.get(manage).content.decode()
    assert "Prize draw" in page and "Entries: 10" in page and "Drawn Member" not in page
    won = draw.run(found, found.closes_at + timedelta(minutes=1))
    assert "Drawn Member" not in client.get(manage).content.decode()
    draw.respond(won.member, won, accept=True)
    assert "Drawn Member" in client.get(manage).content.decode()


def test_the_form_offers_a_draw_only_while_the_switch_is_on(client, giving_on, shop, shop_owner):
    new = reverse("giving:new", kwargs={"org": shop.slug})
    client.force_login(shop_owner)
    assert 'name="draw"' not in client.get(new).content.decode()
    giving_on(grants_enabled=True, winners_enabled=True)
    assert config.winners_enabled()
    assert 'name="draw"' in client.get(new).content.decode()
