"""M1 tests (the near-me checks run on the Find page's Nonprofits tab since FD1; FD1's own are in apps/nearme/tests/test_fd1_pages.py), strict Israel and United States separation on one domain: every list shows only the visitor's market and never the other country's rows, for both markets, while a direct link to the other country's day, organization, profile or browse page keeps opening (owner, 2026-11-10; Explore, Calendar and Perks are covered in apps/core/tests/test_market_defaults.py)."""

import re
from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.events.tests.conftest import make_day
from apps.home import feed
from apps.hours import find
from apps.orgs import services
from apps.orgs.models import Organization
from apps.orgs.registry import browse as register

from .conftest import DETAILS

pytestmark = pytest.mark.django_db
MARKETS = (("US", "IL"), ("IL", "US"))  # (the visitor's market, the other country)
OWN = {"US": "990000002", "IL": "589990019"}  # one active entry of each register (made-up)
NAMES = {"US": "United States", "IL": "Israel"}


def visit(client, market, name, *args, **query):
    client.cookies["bv_market"] = market
    return client.get(reverse(name, args=args), query)


@pytest.mark.parametrize(("market", "other"), MARKETS)
def test_the_totals_on_the_landing_and_nonprofit_pages_count_one_country(
    client, us_registry, il_registry, market, other
):
    for name in ("pages:home", "pages:nonprofits"):
        registers = visit(client, market, name).context["registers"]
        assert [place.key for place in registers["countries"]] == [market]
        assert registers["total"] == register.summary(market)["total"]
        html = visit(client, market, name).content.decode().split('id="register-total-title"')[1]
        section = html.split("</section>")[0]
        assert NAMES[market] in section and NAMES[other] not in section


@pytest.mark.parametrize(("market", "other"), MARKETS)
def test_the_browse_pages_link_to_no_other_country(client, us_registry, il_registry, market, other):
    start = visit(client, market, "orgs:browse_start")
    assert start.headers["Location"] == reverse("orgs:browse", args=[market])
    page = visit(client, market, "orgs:browse", market)
    html = page.content.decode()
    assert f"/nonprofits/{other}/" not in html and f"country={other}" not in html
    assert {p["label"] for p in page.context["places"]} and "switch" not in page.context


@pytest.mark.parametrize(("market", "other"), MARKETS)
def test_the_find_page_searches_and_offers_one_country(
    client, us_registry, il_registry, market, other
):
    for asked in (market, other):  # an address that names the other country changes nothing
        response = visit(client, market, "orgs:find", q="example", country=asked)
        assert {entry.country for entry in response.context["results"]} == {market}
        html = response.content.decode()
        assert "<option" not in html.split('role="search"')[1].split("</form>")[0]
        assert f'name="country" value="{market}"' in html


@pytest.mark.parametrize(("market", "other"), MARKETS)
def test_registration_offers_the_market_and_another_country_only(client, stranger, market, other):
    client.force_login(stranger)
    form = visit(client, market, "orgs:new", kind="nonprofit").context["form"]
    codes = [code for code, _label in form.fields["country"].choices]
    assert codes == sorted([market, "other"], key=lambda c: ["IL", "US", "other"].index(c))
    assert other not in codes and form["country"].value() == market
    html = visit(client, market, "orgs:new", kind="nonprofit").content.decode()
    assert not re.search(rf'<option value="{other}"', html)


@pytest.mark.parametrize(("market", "other"), MARKETS)
def test_a_claim_link_of_the_other_country_still_fills_its_own_form(
    client, stranger, us_registry, il_registry, market, other
):
    client.force_login(stranger)
    form = visit(
        client, market, "orgs:new", kind="nonprofit", country=other, number=OWN[other]
    ).context["form"]
    assert form["country"].value() == other  # the shared link keeps working
    assert [code for code, _ in form.fields["country"].choices] == sorted(
        [market, other, "other"], key=["IL", "US", "other"].index
    )


@pytest.mark.parametrize(("market", "other"), MARKETS)
def test_log_hours_finds_and_recalls_one_country(
    client, stranger, us_registry, il_registry, market, other
):
    here = services.register(stranger, {**DETAILS, "name": "Example Here", "country": market})
    there = services.register(stranger, {**DETAILS, "name": "Example There", "country": other})
    for each in (here, there):
        services.review(each, "approved", None)
    client.force_login(stranger)
    context = visit(client, market, "hours:new", q="example").context
    assert [o.name for o in context["joined"]] == ["Example Here"]
    assert {entry.country for entry in context["entries"]} == {market}
    assert find.look(stranger, "example", market)["joined"] == context["joined"]


@pytest.mark.parametrize(("market", "other"), MARKETS)
def test_the_members_suggested_days_are_the_markets(org, stranger, market, other):
    make_day(org, title="Day here", country=market)
    make_day(org, title="Day there", country=other)
    shown = [d.title for d in feed.open_days(stranger, timezone.now(), market)]
    assert shown == ["Day here"]
    assert len(feed.open_days(stranger, timezone.now())) == 2  # no market known: unscoped


@pytest.mark.parametrize(("market", "other"), MARKETS)
def test_direct_links_to_the_other_country_keep_opening(
    client, org, us_registry, il_registry, market, other
):
    day = make_day(
        org, title="Day there", country=other, starts_at=timezone.now() + timedelta(days=5)
    )
    other_org = Organization.objects.get(pk=org.pk)
    other_org.country = other
    other_org.save()
    client.cookies["bv_market"] = market
    assert client.get(reverse("events:detail", args=[day.pk])).status_code == 200
    assert client.get(reverse("orgs:page", args=[org.slug])).status_code == 200
    unclaimed = reverse("orgs:listed", args=[other, OWN[other]])
    assert client.get(unclaimed).status_code == 200
    assert client.get(reverse("orgs:browse", args=[other])).status_code == 200


@pytest.mark.parametrize(("market", "other"), MARKETS)
def test_find_lists_only_the_markets_nonprofits(client, org, market, other, monkeypatch):
    from apps.nearme import config  # noqa: PLC0415

    monkeypatch.setattr(config, "settings", lambda: config.Settings(enabled=True))
    org.country, org.city = market, {"US": "Austin", "IL": "Tel Aviv"}[market]
    org.save()
    there = services.register(org.memberships.first().user, {**DETAILS, "name": "Far Away Hall"})
    there.country, there.city = other, {"US": "Austin", "IL": "Tel Aviv"}[other]
    there.save()
    services.review(there, "approved", None)
    client.cookies["bv_market"] = market
    body = client.get(reverse("nearme:find"), {"tab": "nonprofits"}).content.decode()
    assert org.name in body and "Far Away Hall" not in body
    typed = client.get(
        reverse("nearme:find"), {"tab": "nonprofits", "near": there.city}
    ).content.decode()
    assert "Far Away Hall" not in typed  # the other country's city is not even found
