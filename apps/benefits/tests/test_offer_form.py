"""The business's offer pages (G4): Your offers on the Offers page, List an offer, and Withdraw. Owners and admins act and the rest of the team reads; a nonprofit, a stranger and a business waiting for approval get nothing to act on; what the rules refuse comes back next to the field; days run to the end of the last day on the business's clock; and every page answers 404 while the engine is off."""

from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

import pytest
from django.utils import timezone

from apps.benefits import engine, inventory
from apps.benefits.models import Offer
from apps.benefits.wall import clock
from apps.core import country

from .conftest import DAY0

NEW = "/en/o/corner-shop/manage/offers/new/"
OFFERS = "/en/o/corner-shop/manage/offers/"
ZONE = ZoneInfo(country.default_time_zone("US"))


def today():
    return timezone.now().astimezone(ZONE).date()


def form(**changes):
    data = {
        "kind": "item",
        "title": "Free coffee and a pastry",
        "units": "28",
        "value_per_unit": "6.00",
        "metro": "",
        "min_level": "0",
        "categories": ["food"],
        "starts_on": str(today() - timedelta(days=4)),
        "ends_on": str(today() + timedelta(days=14)),
        "use_by_on": "",
        "per_member_limit": "1",
        "terms": "One per visit. Made-up terms.",
    }
    data.update(changes)
    return data


def withdraw_url(offer):
    return f"{OFFERS}{offer.pk}/withdraw/"


def test_every_page_answers_404_while_the_engine_is_off(client, shop, shop_owner, make_offer):
    client.force_login(shop_owner)
    assert 'id="your-offers"' not in client.get(OFFERS).content.decode()
    assert client.get(NEW).status_code == 404
    assert client.post(NEW, form()).status_code == 404
    assert client.post(f"{OFFERS}1/withdraw/").status_code == 404
    assert Offer.objects.count() == 0


def test_the_owner_sees_every_offer_with_its_state_and_can_list_or_withdraw(
    client, engine_on, shop, shop_owner, staff_member, make_offer
):
    make_offer(title="Open offer")
    waiting = make_offer(title="Waiting offer", state="pending")
    refused = make_offer(title="Refused offer", state="pending")
    inventory.reject(staff_member, refused, "Too vague to approve")
    client.force_login(shop_owner)
    html = client.get(OFFERS).content.decode()
    panel = html.split('id="your-offers"', 1)[1].split("</section>")[0]
    assert "Open offer" in panel and "Approved" in panel
    assert "Waiting offer" in panel and "Waiting for staff" in panel
    assert "Staff did not approve this offer: Too vague to approve" in panel
    assert panel.count(">Withdraw<") == 3 and "List an offer" in panel
    assert f'action="{withdraw_url(waiting)}"' in panel
    assert "claimed" not in panel.lower()  # no claim numbers: they wait for G9's floor of 10


def test_the_team_reads_but_does_not_act(client, engine_on, shop, staff_user, make_offer):
    make_offer(title="Open offer")
    client.force_login(staff_user)  # Sam is on the shop's staff
    panel = client.get(OFFERS).content.decode().split('id="your-offers"', 1)[1]
    assert "Open offer" in panel and "Owners and admins list offers" in panel
    assert ">Withdraw<" not in panel and "List an offer" not in panel.split("</section>")[0]
    page = client.get(NEW, follow=True)
    assert "Owners and admins of an approved business list offers." in page.content.decode()
    assert Offer.objects.count() == 1


def test_a_business_waiting_for_approval_is_told_to_wait(client, engine_on, pending_shop):
    client.force_login(pending_shop.memberships.get().user)
    html = client.get(f"/en/o/{pending_shop.slug}/manage/offers/").content.decode()
    assert "You can list offers once we approve your business." in html
    response = client.get(f"/en/o/{pending_shop.slug}/manage/offers/new/")
    assert response.status_code == 302 and response["Location"].endswith("/manage/offers/")


def test_a_nonprofit_and_a_stranger_get_nothing(client, engine_on, org, owner, stranger, shop):
    client.force_login(owner)
    assert client.get(f"/en/o/{org.slug}/manage/offers/new/").status_code == 404
    client.force_login(stranger)
    assert client.get(NEW).status_code == 404
    assert client.post(NEW, form()).status_code == 404


def test_listing_an_offer_makes_it_and_sends_it_to_staff(
    client, engine_on, shop, shop_owner, django_assert_num_queries
):
    client.force_login(shop_owner)
    response = client.post(NEW, form(use_by_on=str(today() + timedelta(days=20))), follow=True)
    html = response.content.decode()
    assert response.redirect_chain[-1][0] == OFFERS
    assert "Sent to staff: Free coffee and a pastry." in html
    (offer,) = Offer.objects.all()
    assert (offer.state, offer.units, offer.stock, offer.currency) == ("pending", 28, 28, "USD")
    assert offer.created_by == shop_owner and offer.categories == ["food"]
    first = today() - timedelta(days=4)
    assert offer.starts_at == datetime.combine(first, time.min, tzinfo=clock(shop))
    last = today() + timedelta(days=14)  # runs to the end of the last day
    assert offer.ends_at == datetime.combine(last + timedelta(days=1), time.min, tzinfo=ZONE)
    use_by = today() + timedelta(days=21)
    assert offer.use_by == datetime.combine(use_by, time.min, tzinfo=ZONE)
    assert "Waiting for staff" in html.split('id="your-offers"', 1)[1]


def test_an_empty_use_by_day_is_the_last_day(client, engine_on, shop, shop_owner):
    client.force_login(shop_owner)
    client.post(NEW, form())
    offer = Offer.objects.get()
    assert offer.use_by == offer.ends_at


def test_the_admin_lists_an_offer_too(client, engine_on, shop, admin_user):
    client.force_login(admin_user)
    assert client.post(NEW, form()).status_code == 302
    assert Offer.objects.get().created_by == admin_user


@pytest.mark.parametrize(
    ("change", "field", "text"),
    [
        (
            {"ends_on": "2020-01-01", "starts_on": "2020-02-01"},
            "ends_on",
            "It must end after it starts",
        ),
        ({"units": "100001"}, "units", "Between 1 and 100000 units."),
        ({"per_member_limit": "29"}, "per_member_limit", "A whole number from 1 to 28."),
        ({"categories": ["nonsense"]}, "categories", "Select a valid choice"),
        ({"value_per_unit": "6.123"}, "value_per_unit", "no more than 2 decimal places"),
        ({"title": ""}, "title", "This field is required"),
    ],
)
def test_what_the_rules_refuse_comes_back_next_to_the_field(
    client, engine_on, shop, shop_owner, change, field, text
):
    client.force_login(shop_owner)
    response = client.post(NEW, form(**change))
    assert response.status_code == 200 and Offer.objects.count() == 0
    assert text in " ".join(response.context["form"].errors[field])
    assert 'class="errorlist"' in response.content.decode()


def test_the_form_asks_for_every_field_the_rules_take(client, engine_on, shop, shop_owner):
    client.force_login(shop_owner)
    html = client.get(NEW).content.decode()
    for name in ("kind", "title", "units", "value_per_unit", "metro", "min_level", "categories"):
        assert f'name="{name}"' in html
    for name in ("starts_on", "ends_on", "use_by_on", "per_member_limit", "terms"):
        assert f'name="{name}"' in html
    assert 'type="date"' in html and "Send to staff" in html
    assert "Austin" not in html and "Every Active member" in html and "Level 20" in html


def test_withdraw_takes_an_offer_back_and_only_for_owners_and_admins(
    client, engine_on, shop, shop_owner, staff_user, make_offer
):
    offer = make_offer()
    client.force_login(staff_user)
    page = client.post(withdraw_url(offer), follow=True).content.decode()
    assert "Owners and admins take an offer back." in page
    assert Offer.objects.get(pk=offer.pk).state == "approved"
    client.force_login(shop_owner)
    assert client.get(withdraw_url(offer)).status_code == 405
    page = client.post(withdraw_url(offer), follow=True).content.decode()
    assert "Withdrawn: Free coffee." in page
    assert Offer.objects.get(pk=offer.pk).state == "withdrawn"


def test_an_offer_of_another_business_is_not_found(
    client, engine_on, shop, second_shop, shop_owner, make_offer
):
    other = make_offer(business=second_shop)
    client.force_login(shop_owner)
    assert client.post(withdraw_url(other)).status_code == 404
    assert Offer.objects.get(pk=other.pk).state == "approved"


def test_an_offer_listed_here_reaches_the_wall_once_staff_approve_it(
    client, engine_on, shop, shop_owner, staff_member, members
):
    client.force_login(shop_owner)
    client.post(
        NEW, form(title="Fresh pastry", ends_on=str(today() + timedelta(days=2))), follow=True
    )  # following the redirect reads the owner's notice, so the member does not get it
    offer = Offer.objects.get()
    (member,) = members(1)
    client.force_login(member)
    assert "Fresh pastry" not in client.get("/en/rewards/offers/").content.decode()
    inventory.approve(staff_member, offer)
    engine.release(offer)
    page = client.get("/en/rewards/offers/").content.decode()
    assert "Fresh pastry" in page and "Corner Shop" in page
    assert DAY0
