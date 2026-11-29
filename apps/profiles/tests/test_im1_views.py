"""IM1: profile views are daily totals and nothing else. No viewer identity is stored, the owner's own views and bots are not counted, and the switch is OFF until legal item 151a."""

from datetime import date, timedelta

from django.urls import reverse
from django.utils import timezone

from apps.accounts import services as accounts
from apps.profiles import viewcount
from apps.profiles.models import ViewDay

BROWSER = "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 Safari/604.1"


def page(profile):
    return reverse("profiles:detail", kwargs={"handle": profile.handle})


def total(owner):
    return sum(ViewDay.objects.filter(owner=owner).values_list("count", flat=True))


def test_nothing_is_counted_while_the_switch_is_off(client, public_vera, impact_switch):
    impact_switch(views_enabled=False)
    assert client.get(page(public_vera), HTTP_USER_AGENT=BROWSER).status_code == 200
    assert not ViewDay.objects.exists()


def test_a_visitors_view_adds_to_the_days_total(client, public_vera, impact_switch):
    impact_switch(views_enabled=True)
    for _ in range(3):
        client.get(page(public_vera), HTTP_USER_AGENT=BROWSER)
    rows = ViewDay.objects.all()
    assert [(row.owner_id, row.kind, row.item, row.day, row.count) for row in rows] == [
        (public_vera.user_id, "profile", 0, timezone.now().date(), 3)
    ]


def test_the_owners_own_views_are_not_counted(client, public_vera, impact_switch):
    impact_switch(views_enabled=True)
    client.force_login(public_vera.user)
    client.get(page(public_vera), HTTP_USER_AGENT=BROWSER)  # their own page by its public link
    client.get(reverse("profiles:me"), HTTP_USER_AGENT=BROWSER)
    assert not ViewDay.objects.exists()


def test_bots_previews_head_requests_and_empty_agents_are_not_counted(
    client, public_vera, impact_switch
):
    impact_switch(views_enabled=True)
    for agent in (
        "Googlebot/2.1 (+http://www.google.com/bot.html)",
        "WhatsApp/2.23 A",
        "facebookexternalhit/1.1",
        "Slackbot-LinkExpanding 1.0",
        "python-requests/2.31",
        "",
    ):
        client.get(page(public_vera), HTTP_USER_AGENT=agent)
    client.head(page(public_vera), HTTP_USER_AGENT=BROWSER)
    client.get(page(public_vera), HTTP_USER_AGENT=BROWSER, HTTP_SEC_PURPOSE="prefetch")
    assert not ViewDay.objects.exists()


def test_a_private_page_that_answers_404_is_not_counted(client, volunteer, impact_switch):
    impact_switch(views_enabled=True)
    from apps.profiles import services  # noqa: PLC0415

    private = services.profile_for(volunteer)
    assert client.get(page(private), HTTP_USER_AGENT=BROWSER).status_code == 404
    assert not ViewDay.objects.exists()


def test_the_table_has_no_column_that_could_hold_a_viewer():
    names = {field.name for field in ViewDay._meta.get_fields()}
    assert names == {"id", "owner", "kind", "item", "day", "count"}
    foreign = [f.name for f in ViewDay._meta.get_fields() if f.is_relation]
    assert foreign == ["owner"]  # the one link is to whose item it is


def test_nothing_of_the_viewer_is_stored_or_set(client, public_vera, walt, impact_switch):
    impact_switch(views_enabled=True)
    client.force_login(walt)
    before = dict(client.session.items())
    response = client.get(page(public_vera), HTTP_USER_AGENT=BROWSER, REMOTE_ADDR="203.0.113.9")
    assert response.status_code == 200 and total(public_vera.user) == 1
    stored = {str(value) for row in ViewDay.objects.values() for value in row.values()}
    assert all(walt.email not in value and "203.0.113.9" not in value for value in stored)
    assert set(ViewDay.objects.values_list("owner_id", flat=True)) == {public_vera.user_id}
    assert dict(client.session.items()) == before  # the session was not touched
    assert set(response.cookies) <= {
        "csrftoken"
    }  # the page's own forms set that one; the counter sets none


def test_a_signed_in_viewer_and_a_visitor_leave_the_same_kind_of_row(
    client, public_vera, walt, impact_switch
):
    impact_switch(views_enabled=True)
    client.get(page(public_vera), HTTP_USER_AGENT=BROWSER)
    client.force_login(walt)
    client.get(page(public_vera), HTTP_USER_AGENT=BROWSER)
    assert ViewDay.objects.count() == 1 and total(public_vera.user) == 2  # one row, two views


def test_old_totals_are_deleted_after_the_kept_days(public_vera, impact_switch):
    impact_switch(views_enabled=True, views_keep_days=400)
    today = date(2026, 11, 28)
    ViewDay.objects.create(
        owner=public_vera.user, kind="profile", day=today - timedelta(days=401), count=4
    )
    ViewDay.objects.create(
        owner=public_vera.user, kind="profile", day=today - timedelta(days=399), count=2
    )
    assert viewcount.prune(today) == 1
    assert total(public_vera.user) == 2


def test_the_totals_are_in_the_data_download_and_go_with_the_account(public_vera, impact_switch):
    impact_switch(views_enabled=True)
    ViewDay.objects.create(owner=public_vera.user, kind="profile", day=date(2026, 11, 2), count=5)
    part = accounts.export_data(public_vera.user)["view_totals"]
    assert part == [{"kind": "profile", "item": 0, "day": "2026-11-02", "count": 5}]
    public_vera.user.delete()
    assert not ViewDay.objects.exists()


def test_the_daily_job_deletes_old_totals_even_with_the_email_off(public_vera, impact_switch):
    from django.core.management import call_command  # noqa: PLC0415

    impact_switch(views_enabled=True, digest_enabled=False, views_keep_days=400)
    today = timezone.now().date()
    ViewDay.objects.create(
        owner=public_vera.user, kind="profile", day=today - timedelta(days=500), count=3
    )
    ViewDay.objects.create(
        owner=public_vera.user, kind="profile", day=today - timedelta(days=5), count=2
    )
    call_command("notify_openings", stdout=__import__("io").StringIO())
    assert total(public_vera.user) == 2
