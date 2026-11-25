"""The volunteer grant pledge: stored in the smallest unit of the country's currency, one live row for each business, a changed rate keeping the rate past hours were worked under; and the lines on a nonprofit's hours report, which appear only from 10 colleagues and name no one. The site moves no money."""

import csv
import io
from datetime import timedelta
from decimal import Decimal

import pytest
from django.db import IntegrityError, transaction
from django.urls import reverse
from django.utils import timezone

from apps.company import grantlines, grants
from apps.company.models import Grant
from apps.orgs import services as orgs
from apps.orgs.tests.conftest import DETAILS

from .conftest import put_hours

pytestmark = pytest.mark.django_db
TODAY = timezone.localdate()


def test_a_pledge_is_stored_in_cents_in_the_countrys_currency(shop, shop_owner):
    row = grants.pledge(shop_owner, shop, "15")
    assert (row.per_hour, row.currency, row.started_on, row.live) == (1500, "USD", TODAY, True)
    assert grants.rate_text(row) == "$15"
    assert grants.rate_text(grants.pledge(shop_owner, shop, "7.5")) == "$7.50"


def test_an_israeli_business_pledges_in_shekels(stranger):
    business = orgs.register(
        stranger,
        {**DETAILS, "kind": "business", "name": "Haifa Cafe", "country": "IL", "city": "Haifa"},
    )
    orgs.review(business, "approved", None)
    row = grants.pledge(stranger, business, "40")
    assert (row.currency, grants.rate_text(row)) == ("ILS", "₪40")


@pytest.mark.parametrize(
    "typed", ["", "0", "0.00", "-5", "abc", "1,5", "1.234", "501", "1000000", " "]
)
def test_a_wrong_amount_is_refused(shop, shop_owner, typed):
    with pytest.raises(orgs.RuleError):
        grants.pledge(shop_owner, shop, typed)
    assert Grant.objects.count() == 0


def test_the_most_for_one_hour_is_accepted(shop, shop_owner):
    assert grants.pledge(shop_owner, shop, "500").per_hour == 50000


def test_only_owners_and_admins_of_an_approved_business_pledge(
    shop, admin_user, staff_user, stranger, org, owner
):
    grants.pledge(admin_user, shop, "10")
    for who, business in ((staff_user, shop), (stranger, shop), (owner, org)):
        with pytest.raises(orgs.RuleError):
            grants.pledge(who, business, "10")
        with pytest.raises(orgs.RuleError):
            grants.end(who, business)


def test_a_country_with_no_currency_has_no_pledge(shop, shop_owner):
    shop.country = "FR"
    shop.save()
    with pytest.raises(orgs.RuleError):
        grants.pledge(shop_owner, shop, "10")


def test_the_same_rate_again_changes_nothing_and_a_rate_set_today_is_replaced(shop, shop_owner):
    first = grants.pledge(shop_owner, shop, "10")
    assert grants.pledge(shop_owner, shop, "10").pk == first.pk
    again = grants.pledge(shop_owner, shop, "12")
    assert again.pk == first.pk and again.per_hour == 1200 and Grant.objects.count() == 1


def test_a_new_rate_later_ends_the_old_row_and_starts_another(shop, shop_owner):
    old = grants.pledge(shop_owner, shop, "10")
    Grant.objects.filter(pk=old.pk).update(started_on=TODAY - timedelta(days=30))
    new = grants.pledge(shop_owner, shop, "20")
    old.refresh_from_db()
    assert old.ended_on == TODAY - timedelta(days=1) and new.started_on == TODAY and new.live
    assert grants.current(shop).pk == new.pk


def test_ending_a_pledge_leaves_none_live_and_keeps_the_row(shop, shop_owner):
    grants.pledge(shop_owner, shop, "10")
    grants.end(shop_owner, shop)
    assert grants.current(shop) is None
    assert Grant.objects.get().ended_on == TODAY


def test_the_database_allows_one_live_pledge_for_each_business(shop):
    Grant.objects.create(business=shop, per_hour=100, currency="USD", started_on=TODAY)
    with pytest.raises(IntegrityError), transaction.atomic():
        Grant.objects.create(business=shop, per_hour=200, currency="USD", started_on=TODAY)


@pytest.fixture
def pledged(shop, shop_owner, company_switch):
    company_switch(grants_enabled=True)
    row = grants.pledge(shop_owner, shop, "15")
    Grant.objects.filter(pk=row.pk).update(started_on=TODAY - timedelta(days=60))
    return row


def span(days=30):
    return TODAY - timedelta(days=days), TODAY


def test_a_line_shows_from_ten_colleagues_with_hours_and_amount(pledged, shop, org, colleagues):
    team = colleagues(shop, 9)
    for who in team:
        put_hours(who, org, 120)
    assert grantlines.lines(org, *span()) == []  # nine people: no line, not even the company's name
    put_hours(colleagues(shop, 1)[0], org, 120)
    (line,) = grantlines.lines(org, *span())
    assert (line.business, line.rate, line.people, line.hours, line.amount) == (
        shop,
        "$15",
        10,
        "20",
        "$300",
    )


def test_hours_hold_back_by_consent_by_pledge_start_and_by_status(pledged, shop, org, colleagues):
    Grant.objects.update(started_on=TODAY - timedelta(days=10))
    for who in colleagues(shop, 10, counting_days=5):
        put_hours(who, org, 60, days_ago=2)  # counts
        put_hours(who, org, 600, days_ago=8)  # before they ticked
        put_hours(who, org, 600, days_ago=1, status="pending")
    for who in colleagues(shop, 3, counting_days=None):
        put_hours(who, org, 600, days_ago=1)  # never ticked
    (line,) = grantlines.lines(org, *span())
    assert (line.people, line.hours) == (10, "10")


def test_a_changed_rate_gives_a_line_for_each_stretch(pledged, shop, shop_owner, org, colleagues):
    Grant.objects.update(started_on=TODAY - timedelta(days=60), ended_on=TODAY - timedelta(days=11))
    Grant.objects.create(
        business=shop, per_hour=3000, currency="USD", started_on=TODAY - timedelta(days=10)
    )
    for who in colleagues(shop, 10, counting_days=50):
        put_hours(who, org, 60, days_ago=20)
        put_hours(who, org, 60, days_ago=4)
    lines = grantlines.lines(org, *span(40))
    assert sorted((line.rate, line.amount) for line in lines) == [("$15", "$150"), ("$30", "$300")]


def test_only_pledges_of_the_nonprofits_country_and_of_approved_businesses_are_listed(
    pledged, shop, org, colleagues
):
    for who in colleagues(shop, 10):
        put_hours(who, org, 60)
    assert len(grantlines.lines(org, *span())) == 1
    shop.country = "IL"
    shop.save()
    assert grantlines.lines(org, *span()) == []
    shop.country, shop.status = "US", "pending"
    shop.save()
    assert grantlines.lines(org, *span()) == []


def test_nothing_is_listed_while_the_switch_is_off_or_for_a_business(
    pledged, shop, org, colleagues, company_switch
):
    for who in colleagues(shop, 10):
        put_hours(who, org, 60)
    assert grantlines.lines(shop, *span()) == []
    company_switch(grants_enabled=False)
    assert grantlines.lines(org, *span()) == []


def test_a_business_name_that_could_run_as_a_formula_is_plain_text(pledged, shop, org, colleagues):
    shop.name = "=HYPERLINK(1)"
    shop.save()
    for who in colleagues(shop, 10):
        put_hours(who, org, 60)
    rows = grantlines.csv_rows(grantlines.lines(org, *span()))
    assert rows[-1][0] == "'=HYPERLINK(1)"
    assert grantlines.csv_rows([]) == []


@pytest.fixture
def report_open(settings):
    settings.HOURS_REPORT_OPEN = True


def asked(client, who, name, org, days=30):
    client.force_login(who)
    first, last = span(days)
    return client.get(
        reverse(name, kwargs={"org": org.slug}),
        {"start": first.isoformat(), "end": last.isoformat()},
    )


def test_the_hours_report_page_shows_a_grant_from_ten_colleagues(
    client, pledged, shop, org, owner, colleagues, report_open, english
):
    team = colleagues(shop, 9)
    for who in team:
        put_hours(who, org, 120)
    html = asked(client, owner, "hours:report", org).content.decode()
    assert "Company volunteer grants" not in html and "Corner Shop" not in html
    put_hours(colleagues(shop, 1)[0], org, 120)
    html = asked(client, owner, "hours:report", org).content.decode()
    assert "Company volunteer grants" in html and "Corner Shop" in html and "$300" in html
    assert not any(who.display_name in html for who in team)  # a grant names no volunteer


def test_the_hours_csv_ends_with_the_grant_lines(
    client, pledged, shop, org, owner, colleagues, report_open, english
):
    for who in colleagues(shop, 10):
        put_hours(who, org, 120)
    body = asked(client, owner, "hours:report_csv", org).content.decode("utf-8-sig")
    rows = list(csv.reader(io.StringIO(body)))
    assert ["Company volunteer grants", "", "", "", ""] in rows
    assert ["Corner Shop", "$15", "10", "20", "$300"] in rows
    total = next(row for row in rows if row[0] == "Total")
    assert total[3] == "1200" and rows.index(total) < rows.index(
        ["Company volunteer grants", "", "", "", ""]
    )
    assert Decimal("300") == Decimal(1500) * 1200 / 60 / 100


def test_the_hours_csv_is_unchanged_when_no_grant_applies(
    client, shop, org, owner, colleagues, report_open, english
):
    for who in colleagues(shop, 10):
        put_hours(who, org, 120)
    body = asked(client, owner, "hours:report_csv", org).content.decode("utf-8-sig")
    assert "Company volunteer grants" not in body and body.rstrip().splitlines()[-1].startswith(
        "Total"
    )
