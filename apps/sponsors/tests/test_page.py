"""The plans page for each viewer, the choose POST, the business dashboard reading plan_for, Hebrew mirroring, and a page with no inline styles or scripts."""

import json
import re

import pytest
from django.urls import reverse

from apps.sponsors import catalog, services
from apps.sponsors.models import SponsorshipChange, SponsorshipChoice

pytestmark = pytest.mark.django_db
NAMES = ["Starter", "Basic", "Pro", "Ultimate"]


@pytest.fixture(autouse=True)
def tiers_shown(monkeypatch):
    """These tests are about the four plans, which the page shows once a price exists (slice L6a; the founding-partner offer shown until then is in test_founding.py)."""
    monkeypatch.setattr(catalog, "prices_exist", lambda: True)


def page(client):
    return client.get(reverse("pages:plans"))


def forms_in(response):
    return re.findall(r'<form method="post" action="[^"]*plans/choose/"', response.content.decode())


def test_a_visitor_sees_four_plans_in_order_and_a_way_to_join(client):
    response = page(client)
    html = response.content.decode()
    assert response.status_code == 200
    positions = [html.index(f'<h3 class="plan-band">{name}</h3>') for name in NAMES]
    assert positions == sorted(positions)
    assert "Join as a business to choose a plan" in html
    assert "?as=business" in html and "/login/?next=/en/plans/" in html
    assert forms_in(response) == [] and "Choose Pro" not in html
    assert html.count("Pricing is agreed when you join") == 4
    assert "1 star" in html and "2 stars" in html and "3 stars" in html and "4 stars" in html


def test_the_page_says_no_business_has_joined_yet(client):
    html = page(client).content.decode()
    assert "No business has joined yet, so nothing can be redeemed today." in html


def test_each_plan_shows_its_numbers(client):
    html = page(client).content.decode()
    assert "Discounts of <bdi>5%</bdi> to <bdi>20%</bdi>" in html  # Starter only
    assert html.count("<bdi>25%</bdi>") == 3
    assert "No gift cards" in html and "No free backup" in html
    for high in ("10,000", "100,000", "1,000,000"):
        assert f"<bdi>1</bdi> to <bdi>{high}</bdi>" in html
    for posts in (2, 5, 10, 25):
        assert f"Posts visible to members each month: {posts}" in html
    assert html.count("Logo and links displayed in rotation") == 4
    assert html.count("Business listed as an official sponsor") == 4
    assert html.count("Free backup") == 3


def test_the_hebrew_page_is_right_to_left_and_has_no_inline_code(client):
    response = client.get("/he/plans/")
    html = response.content.decode()
    assert response.status_code == 200 and 'dir="rtl"' in html and 'lang="he"' in html
    assert "<bdi>25%</bdi>" in html  # the percent sign cannot split from its number
    assert "<bdi>1,000,000</bdi>" in html  # grouped, though Django leaves Hebrew ungrouped
    assert (
        " style=" not in html
        and "<script" not in html.replace("<script src=", "")
        and " onclick=" not in html
    )


def test_a_nonprofit_owner_is_told_to_register_a_business(client, org, owner):
    client.force_login(owner)
    response = page(client)
    html = response.content.decode()
    assert "Register a business to choose one" in html and "kind=business" in html
    assert forms_in(response) == []


def test_an_owner_without_a_plan_sees_a_choose_button_on_every_plan(client, shop, shop_owner):
    client.force_login(shop_owner)
    response = page(client)
    html = response.content.decode()
    assert len(forms_in(response)) == 4
    assert "No plan chosen yet" in html and "Sponsorship plan of Corner Shop" in html
    for name in NAMES:
        assert f"Choose {name}" in html
    assert f'name="org" value="{shop.slug}"' in html and "csrfmiddlewaretoken" in html
    assert "Your plan</p>" not in html


def test_an_owner_on_pro_sees_it_marked_and_three_buttons(client, shop, shop_owner):
    services.choose(shop_owner, shop, "pro")
    client.force_login(shop_owner)
    response = page(client)
    html = response.content.decode()
    assert len(forms_in(response)) == 3 and "Choose Pro" not in html
    assert '<p class="plan-current">Your plan</p>' in html
    assert re.search(r'class="plan plan-green is-current" id="plan-pro"', html)
    assert "<strong>Pro</strong>" in html


@pytest.mark.parametrize("who", ["staff_user", "admin_user"])
def test_a_team_member_reads_the_page_without_buttons(client, request, shop, shop_owner, who):
    services.choose(shop_owner, shop, "basic")
    client.force_login(request.getfixturevalue(who))
    response = page(client)
    html = response.content.decode()
    assert response.status_code == 200 and forms_in(response) == []
    assert "Only the owner of Corner Shop can choose its plan." in html
    assert "<strong>Basic</strong>" in html


def test_an_owner_of_two_businesses_switches_with_links(client, shop, second_shop, shop_owner):
    client.force_login(shop_owner)
    html = page(client).content.decode()
    assert f"?org={second_shop.slug}" in html
    other = client.get(reverse("pages:plans"), {"org": second_shop.slug}).content.decode()
    assert "Sponsorship plan of Corner Bakery" in other
    assert f'name="org" value="{second_shop.slug}"' in other


def post(client, shop, key):
    return client.post(reverse("sponsors:choose"), {"org": shop.slug, "plan": key}, follow=True)


def test_the_owner_chooses_and_the_page_confirms(client, shop, shop_owner):
    client.force_login(shop_owner)
    response = post(client, shop, "pro")
    assert response.redirect_chain[-1][0] == f"{reverse('pages:plans')}?org={shop.slug}"
    assert "Your plan is now Pro." in response.content.decode()
    assert services.plan_for(shop).key == "pro"
    response = post(client, shop, "pro")
    assert "Your plan is already Pro." in response.content.decode()
    assert SponsorshipChange.objects.count() == 1


def test_a_staff_member_cannot_post_a_choice(client, shop, staff_user):
    client.force_login(staff_user)
    response = post(client, shop, "ultimate")
    assert "Only the owner of a business can choose its plan." in response.content.decode()
    assert not SponsorshipChoice.objects.exists()


def test_a_stranger_cannot_choose_for_a_business_they_are_not_in(client, shop, stranger):
    client.force_login(stranger)
    response = post(client, shop, "ultimate")
    assert "Only the owner of a business can choose its plan." in response.content.decode()
    assert services.plan_for(shop) is None


def test_a_plan_that_does_not_exist_changes_nothing(client, shop, shop_owner):
    client.force_login(shop_owner)
    assert "That plan does not exist." in post(client, shop, "gold").content.decode()
    assert not SponsorshipChoice.objects.exists()


def test_anonymous_post_goes_to_log_in_and_back_to_the_plans(client, shop):
    response = client.post(reverse("sponsors:choose"), {"org": shop.slug, "plan": "pro"})
    assert response.status_code == 302 and response["Location"].endswith("next=/en/plans/")
    assert not SponsorshipChoice.objects.exists()


def test_choosing_is_post_only(client, shop_owner):
    client.force_login(shop_owner)
    assert client.get(reverse("sponsors:choose")).status_code == 405


def test_the_business_dashboard_shows_the_plan_from_plan_for(client, shop, shop_owner):
    client.force_login(shop_owner)
    url = reverse("orgs:dashboard", kwargs={"org": shop.slug})
    assert "No plan yet" in client.get(url).content.decode()
    services.choose(shop_owner, shop, "pro")
    html = client.get(url).content.decode()
    assert "No plan yet" not in html and re.search(r'class="plan-name">\s*Pro\s*<', html)
    assert f'href="{reverse("pages:plans")}"' in html  # the Sponsorship options button


@pytest.fixture
def notice_off(tmp_path, monkeypatch):
    """The plans file with the launch notice switched off, as the founder will when a business has joined."""
    data = json.loads(catalog.SOURCE.read_text(encoding="utf-8"))
    data["launch_notice"] = False
    path = tmp_path / "plans.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    monkeypatch.setattr(catalog, "SOURCE", path)
    catalog.launch_notice.cache_clear()
    yield
    monkeypatch.undo()
    catalog.launch_notice.cache_clear()


def test_the_notice_goes_when_the_file_switches_it_off(client, notice_off):
    assert "No business has joined yet" not in page(client).content.decode()


@pytest.fixture
def priced(tmp_path, monkeypatch):
    """The plans file with a price on Pro, to see how the founder's price will show."""
    data = json.loads(catalog.SOURCE.read_text(encoding="utf-8"))
    data["plans"][2]["price"] = {"amount": 1200, "currency": "USD", "period": "month"}
    path = tmp_path / "plans.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    monkeypatch.setattr(catalog, "SOURCE", path)
    catalog.all_plans.cache_clear()
    yield
    monkeypatch.undo()
    catalog.all_plans.cache_clear()


def test_a_price_set_in_the_file_replaces_the_sentence_for_that_plan(client, priced):
    html = page(client).content.decode()
    assert "<bdi>1,200</bdi> USD a month" in html
    assert html.count("Pricing is agreed when you join") == 3
