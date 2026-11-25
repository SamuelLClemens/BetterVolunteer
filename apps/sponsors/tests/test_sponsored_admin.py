"""Staff record a sponsored day or quest in the admin (BZ3): the form applies the same rules as the model, keeps no price, and leaves the draft inactive until staff say so."""

from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.events.tests.conftest import make_day
from apps.sponsors.models import SponsoredItem

pytestmark = pytest.mark.django_db
TODAY = timezone.localdate()


@pytest.fixture
def staff(client, django_user_model):
    boss = django_user_model.objects.create_superuser("sol@example.com", "unused-password")
    client.force_login(boss)
    return boss


def post(client, shop, **fields):
    data = {
        "business": shop.pk,
        "kind": "day",
        "event": "",
        "quest": "",
        "starts_on": TODAY.isoformat(),
        "ends_on": (TODAY + timedelta(days=10)).isoformat(),
    }
    return client.post(reverse("admin:sponsors_sponsoreditem_add"), {**data, **fields})


def test_staff_record_a_sponsored_day_and_it_remembers_who(client, staff, shop, org):
    day = make_day(org)
    response = post(client, shop, event=day.pk, host_agreed="on", active="on")
    assert response.status_code == 302
    made = SponsoredItem.objects.get()
    assert (made.business, made.event, made.created_by, made.active) == (shop, day, staff, True)


def test_a_draft_needs_no_tick_but_a_live_day_does(client, staff, shop, org):
    day = make_day(org)
    assert post(client, shop, event=day.pk).status_code == 302  # a draft
    SponsoredItem.objects.all().delete()
    response = post(client, shop, event=day.pk, active="on")  # live without the nonprofit's tick
    assert response.status_code == 200 and "agreed to name the sponsor" in response.content.decode()
    assert not SponsoredItem.objects.exists()


def test_a_quest_of_another_country_is_refused_with_a_sentence(client, staff, shop):
    response = post(client, shop, kind="quest", quest="good-deeds-day", active="on")
    assert response.status_code == 200
    assert "Choose a quest that exists in the business" in response.content.decode()
    assert not SponsoredItem.objects.exists()


def test_the_form_has_no_price_and_lists_the_quests(client, staff):
    html = client.get(reverse("admin:sponsors_sponsoreditem_add")).content.decode()
    assert "giving-tuesday: " in html and "teach: Teach or mentor" in html
    assert "price" not in html.lower() and "amount" not in html.lower()
