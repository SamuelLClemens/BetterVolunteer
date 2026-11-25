"""The business team's page, its CSV, the nonprofit's team days page, the dashboard links and the staff check of a domain: who may open and change what, and that a switch that is off hides its part."""

import csv
import io
from datetime import timedelta

import pytest
from django.contrib import admin
from django.urls import reverse
from django.utils import timezone

from apps.company import domains, grants, teamdays
from apps.company.models import Challenge, Employee, Policy, TeamDay, WorkDomain

from .conftest import make_day, put_hours

pytestmark = pytest.mark.django_db
TODAY = timezone.localdate()


def url(name, org):
    return reverse(f"company:{name}", kwargs={"org": org.slug})


def test_the_manage_page_answers_404_off_for_a_nonprofit_a_pending_business_and_strangers(
    client, shop, org, owner, shop_owner, stranger, company_switch
):
    client.force_login(shop_owner)
    assert client.get(url("manage", shop)).status_code == 404  # every switch is off
    company_switch(join_enabled=True)
    assert client.get(url("manage", shop)).status_code == 200
    client.force_login(owner)
    assert client.get(url("manage", org)).status_code == 404  # a nonprofit
    client.force_login(stranger)
    assert client.get(url("manage", shop)).status_code == 404  # not on the team
    shop.status = "pending"
    shop.save()
    client.force_login(shop_owner)
    assert client.get(url("manage", shop)).status_code == 404


def test_each_section_shows_only_while_its_switch_is_on(
    client, shop, shop_owner, company_switch, english
):
    client.force_login(shop_owner)
    expected = {
        "join_enabled": "Work email domains",
        "team_enabled": "Paid volunteer time",
        "grants_enabled": "Volunteer grant",
        "team_days_enabled": "Team days",
    }
    for flag, title in expected.items():
        company_switch(**{flag: True})
        html = client.get(url("manage", shop)).content.decode()
        assert title in html
        for other, other_title in expected.items():
            if other != flag and other_title != title:
                assert other_title not in html


def test_staff_read_but_cannot_change(client, shop, staff_user, company_switch):
    company_switch(join_enabled=True)
    client.force_login(staff_user)
    page = client.get(url("manage", shop))
    assert (
        page.status_code == 200
        and "Only owners and admins can change these" in page.content.decode()
    )
    assert (
        client.post(
            url("manage", shop), {"action": "domain_add", "domain": "acme.example.com"}
        ).status_code
        == 403
    )
    assert WorkDomain.objects.count() == 0


def test_an_owner_claims_a_domain_and_staff_have_not_checked_it(
    client, shop, shop_owner, company_switch, english
):
    company_switch(join_enabled=True)
    client.force_login(shop_owner)
    response = client.post(
        url("manage", shop),
        {"action": "domain_add", "domain": "https://Acme.example.com/"},
        follow=True,
    )
    html = response.content.decode()
    assert "Staff check it before colleagues can join" in html and "Waiting for staff" in html
    assert list(WorkDomain.objects.values_list("domain", "checked")) == [
        ("acme.example.com", False)
    ]
    row = WorkDomain.objects.get()
    client.post(url("manage", shop), {"action": "domain_remove", "pk": str(row.pk)})
    assert WorkDomain.objects.count() == 0


def test_a_refused_domain_says_why_on_the_page(client, shop, shop_owner, company_switch, english):
    company_switch(join_enabled=True)
    client.force_login(shop_owner)
    html = client.post(
        url("manage", shop), {"action": "domain_add", "domain": "gmail.com"}, follow=True
    ).content.decode()
    assert "not one company" in html and WorkDomain.objects.count() == 0


def test_the_owner_sets_paid_hours_and_a_challenge(client, shop, shop_owner, company_switch):
    company_switch(team_enabled=True)
    client.force_login(shop_owner)
    client.post(url("manage", shop), {"action": "time_off", "hours": "24"})
    assert Policy.objects.get().vto_hours == 24
    client.post(
        url("manage", shop),
        {
            "action": "challenge_add",
            "name": "Spring giving",
            "goal": "80",
            "starts_on": TODAY.isoformat(),
            "ends_on": (TODAY + timedelta(days=20)).isoformat(),
        },
    )
    row = Challenge.objects.get()
    assert (row.name, row.goal_hours) == ("Spring giving", 80)
    client.post(url("manage", shop), {"action": "challenge_remove", "pk": str(row.pk)})
    assert Challenge.objects.count() == 0


def test_the_owner_pledges_and_ends_a_grant(client, shop, shop_owner, company_switch, english):
    company_switch(grants_enabled=True)
    client.force_login(shop_owner)
    html = client.post(
        url("manage", shop), {"action": "grant_set", "amount": "12.50"}, follow=True
    ).content.decode()
    assert (
        "Your pledge: $12.50 for each verified hour" in html and "the site moves no money" in html
    )
    client.post(url("manage", shop), {"action": "grant_end"})
    assert grants.current(shop) is None


def test_an_owner_asks_for_a_team_day(client, shop, shop_owner, org, company_switch):
    company_switch(team_days_enabled=True)
    day = make_day(org, title="Weeding")
    client.force_login(shop_owner)
    html = client.get(url("manage", shop)).content.decode()
    assert "Weeding" in html  # offered in the list
    client.post(
        url("manage", shop), {"action": "day_propose", "event": str(day.pk), "expected": "8"}
    )
    assert TeamDay.objects.get().expected == 8
    client.post(
        url("manage", shop), {"action": "day_withdraw", "pk": str(TeamDay.objects.get().pk)}
    )
    assert TeamDay.objects.get().state == "withdrawn"


def test_an_action_of_a_part_that_is_off_or_unknown_changes_nothing(
    client, shop, shop_owner, company_switch
):
    company_switch(join_enabled=True)  # grants are off
    client.force_login(shop_owner)
    for data in ({"action": "grant_set", "amount": "10"}, {"action": "nonsense"}, {}):
        assert client.post(url("manage", shop), data).status_code == 302
    assert grants.current(shop) is None


def test_a_row_number_that_is_not_a_number_is_harmless(client, shop, shop_owner, company_switch):
    company_switch(join_enabled=True, team_enabled=True, team_days_enabled=True)
    client.force_login(shop_owner)
    for action in ("domain_remove", "challenge_remove", "day_withdraw"):
        assert client.post(url("manage", shop), {"action": action, "pk": "abc"}).status_code == 302


def test_the_csv_holds_the_same_figures_and_names_nobody(
    client, shop, shop_owner, org, colleagues, company_switch, english
):
    company_switch(team_enabled=True)
    team = colleagues(shop, 12)
    for who in team:
        put_hours(who, org, 60)
    shop.name = "=cmd|calc"
    shop.save()
    client.force_login(shop_owner)
    response = client.get(url("report_csv", shop))
    assert (
        response["Content-Type"].startswith("text/csv")
        and "company-corner-shop-" in response["Content-Disposition"]
    )
    assert "no-store" in response["Cache-Control"]
    text = response.content.decode("utf-8-sig")
    rows = list(csv.reader(io.StringIO(text)))
    assert rows[0] == ["Company volunteering", "'=cmd|calc"]
    assert ["Verified hours", "12"] in rows and ["Colleagues who volunteered", "12"] in rows
    assert not any(who.display_name in text for who in team) and "@" not in text


def test_the_csv_shows_a_hidden_figure_as_the_words(
    client, shop, shop_owner, org, colleagues, company_switch, english
):
    company_switch(team_enabled=True)
    for who in colleagues(shop, 3):
        put_hours(who, org, 60)
    client.force_login(shop_owner)
    text = client.get(url("report_csv", shop)).content.decode("utf-8-sig")
    assert ["Verified hours", "Fewer than 10"] in list(csv.reader(io.StringIO(text)))


def test_the_csv_is_for_the_team_only_and_only_while_the_switch_is_on(
    client, shop, shop_owner, stranger, staff_user, company_switch
):
    client.force_login(shop_owner)
    assert client.get(url("report_csv", shop)).status_code == 404
    company_switch(team_enabled=True)
    client.force_login(stranger)
    assert client.get(url("report_csv", shop)).status_code == 404
    client.force_login(staff_user)
    assert client.get(url("report_csv", shop)).status_code == 200  # any team member reads
    client.logout()
    assert client.get(url("report_csv", shop)).status_code == 302


def test_the_nonprofit_answers_team_days(
    client, shop, shop_owner, org, owner, coordinator, staff_user, stranger, company_switch, english
):
    company_switch(team_days_enabled=True)
    first = teamdays.propose(shop_owner, shop, make_day(org, title="Weeding").pk, 6)
    second = teamdays.propose(shop_owner, shop, make_day(org, title="Painting").pk, 4)
    client.force_login(owner)
    html = client.get(url("team_days", org)).content.decode()
    assert "Corner Shop" in html and "Weeding" in html and "hopes to bring 6 colleagues" in html
    client.post(url("team_days", org), {"action": "accept", "pk": str(first.pk)})
    client.force_login(coordinator)
    client.post(url("team_days", org), {"action": "decline", "pk": str(second.pk)})
    assert list(TeamDay.objects.order_by("pk").values_list("state", flat=True)) == [
        "accepted",
        "declined",
    ]
    client.force_login(staff_user)
    assert client.get(url("team_days", org)).status_code == 200
    assert client.post(url("team_days", org), {"action": "accept", "pk": "1"}).status_code == 403
    client.force_login(stranger)
    assert client.get(url("team_days", org)).status_code == 404


def test_the_team_days_page_is_only_for_a_nonprofit_while_its_switch_is_on(
    client, shop, org, shop_owner, owner, company_switch
):
    client.force_login(owner)
    assert client.get(url("team_days", org)).status_code == 404
    company_switch(team_days_enabled=True)
    assert client.get(url("team_days", org)).status_code == 200
    client.force_login(shop_owner)
    assert client.get(url("team_days", shop)).status_code == 404
    client.force_login(owner)
    assert client.post(url("team_days", org), {"action": "accept", "pk": "abc"}).status_code == 302


def test_the_dashboards_link_to_the_parts_that_are_on(
    client, shop, org, shop_owner, owner, company_switch, english
):
    client.force_login(shop_owner)
    dash = reverse("orgs:dashboard", kwargs={"org": shop.slug})
    assert "Company volunteering" not in client.get(dash).content.decode()
    company_switch(join_enabled=True, team_days_enabled=True)
    assert "Company volunteering" in client.get(dash).content.decode()
    teamdays.propose(shop_owner, shop, make_day(org).pk, 3)
    client.force_login(owner)
    html = client.get(reverse("orgs:dashboard", kwargs={"org": org.slug})).content.decode()
    assert "Team days: 1 request waiting" in html


def test_staff_check_a_domain_in_the_admin(client, shop, django_user_model):
    row = WorkDomain.objects.create(business=shop, domain="acme.example.com")
    client.force_login(
        django_user_model.objects.create_superuser("sol@example.com", "unused-password")
    )
    client.post(
        reverse("admin:company_workdomain_changelist"),
        {"action": "mark_checked", "_selected_action": [row.pk]},
    )
    assert domains.checked(shop) == ["acme.example.com"]
    client.post(
        reverse("admin:company_workdomain_changelist"),
        {"action": "mark_unchecked", "_selected_action": [row.pk]},
    )
    assert domains.checked(shop) == []


def test_the_admin_lists_claims_and_never_a_team_place():
    assert WorkDomain in admin.site._registry and Employee not in admin.site._registry
