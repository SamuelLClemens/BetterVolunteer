"""The feature end to end: an approved organisation adds its calendar, its days show labelled in its own market only, update, leave, and count toward the launch gate only."""

import pytest
from django.apps import apps
from django.urls import reverse

from apps.core import launch
from apps.events import openings
from apps.events import services as events
from apps.external import importer, netguard, services
from apps.external.models import ExternalDay, ExternalSource
from apps.orgs.models import Organization
from apps.orgs.services import RuleError

from .conftest import feed_text, soon

URL = "https://calendar.example.org/pantry.ics"


def event(uid, title, days=5, **extra):
    lines = [f"UID:{uid}", f"SUMMARY:{title}", f"DTSTART:{soon(days)}", f"DTEND:{soon(days, 3)}"]
    return "\r\n".join(lines + [f"{k}:{v}" for k, v in extra.items()])


@pytest.fixture
def serve(monkeypatch):
    """The network answers with `box['text']` (or raises `box['error']`); `box['asked']` lists the addresses fetched."""
    box = {"text": feed_text(event("a", "Pantry shift")), "error": None, "asked": []}

    def fetch(url):
        box["asked"].append(url)
        if box["error"]:
            raise netguard.FetchError(box["error"])
        return box["text"].encode()

    monkeypatch.setattr(netguard, "fetch", fetch)
    return box


def add(owner, org, url=URL):
    return services.save(owner, org, url)


def test_off_by_default_nothing_is_listed_or_reachable(client, owner, org):
    client.force_login(owner)
    assert client.get(reverse("external:feed", kwargs={"org": org.slug})).status_code == 404
    assert services.dashboard_url(org, "owner") == ""
    with pytest.raises(RuleError):
        services.save(owner, org, URL)
    assert services.listed("US").count() == 0


def test_an_owner_adds_a_feed_and_its_days_show_labelled(client, on, serve, owner, org):
    source, code = add(owner, org)
    assert code == "ok" and source.last_count == 1
    page = client.get(reverse("events:list")).content.decode()
    assert "Pantry shift" in page and "Listed from" in page and "has not checked this day" in page
    assert 'rel="noopener nofollow noreferrer"' in page
    assert reverse("events:calendar") in client.get(reverse("events:list")).content.decode()
    calendar = client.get(reverse("events:calendar") + "?view=list").content.decode()
    assert "Pantry shift" in calendar and "Listed from" in calendar


def test_the_days_follow_the_organisations_market_only(client, on, serve, owner, org):
    add(owner, org)  # a United States nonprofit
    assert [d.title for d in services.upcoming("US")] == ["Pantry shift"]
    assert services.upcoming("IL") == [] and services.count("IL") == 0
    client.cookies["bv_market"] = "IL"
    assert "Pantry shift" not in client.get(reverse("events:list")).content.decode()
    assert (
        "Pantry shift" not in client.get(reverse("events:calendar") + "?view=list").content.decode()
    )


def test_an_organisation_in_another_country_is_never_listed(on, serve, owner, org):
    Organization.objects.filter(pk=org.pk).update(country="other")
    org.refresh_from_db()
    with pytest.raises(RuleError):
        add(owner, org)


def test_only_owners_and_admins_of_an_approved_nonprofit_may_add(
    on, serve, org, coordinator, staff_user, stranger
):
    for person in (coordinator, staff_user, stranger):
        with pytest.raises(RuleError):
            add(person, org)
    assert not ExternalSource.objects.exists()


def test_a_business_or_a_waiting_nonprofit_cannot(on, serve, other_org, stranger, waiting, owner):
    with pytest.raises(RuleError):
        add(stranger, other_org)  # a business
    with pytest.raises(RuleError):
        add(owner, waiting)  # not approved yet


def test_a_bad_address_is_refused_before_any_request(on, serve, owner, org):
    for bad in (
        "http://calendar.example.org/a.ics",
        "https://127.0.0.1/a.ics",
        "javascript:alert(1)",
        "",
    ):
        with pytest.raises(RuleError):
            add(owner, org, bad)
    assert serve["asked"] == [] and not ExternalSource.objects.exists()


def test_webcal_is_read_as_https(on, serve, owner, org):
    add(owner, org, "webcal://calendar.example.org/pantry.ics")
    assert serve["asked"] == [URL]


def test_the_next_read_updates_and_a_dropped_day_is_withdrawn(on, serve, owner, org):
    source, _ = add(owner, org)
    serve["text"] = feed_text(event("a", "Pantry shift (new room)"), event("b", "Garden day", 8))
    assert importer.refresh(source) == "ok"
    assert sorted(d.title for d in services.upcoming("US")) == [
        "Garden day",
        "Pantry shift (new room)",
    ]
    assert ExternalDay.objects.count() == 2  # updated in place, not duplicated
    serve["text"] = feed_text(event("b", "Garden day", 8))
    importer.refresh(source)
    assert [d.title for d in services.upcoming("US")] == ["Garden day"]
    assert ExternalDay.objects.get(title="Pantry shift (new room)").status == "withdrawn"


def test_a_failed_read_keeps_the_days_and_records_a_short_code(on, serve, owner, org):
    source, _ = add(owner, org)
    serve["error"] = "unreachable"
    assert importer.refresh(source) == "unreachable"
    source.refresh_from_db()
    assert (source.last_error, source.failures) == ("unreachable", 1)
    assert len(services.upcoming("US")) == 1


def test_a_file_that_is_not_a_calendar_is_refused(on, serve, owner, org, monkeypatch):
    serve["text"] = "<html>not a calendar</html>"
    _source, code = add(owner, org)
    assert code == "not_calendar" and ExternalDay.objects.count() == 0


def test_a_staff_hidden_day_stays_hidden_and_a_source_off_hides_all(on, serve, owner, org):
    source, _ = add(owner, org)
    ExternalDay.objects.update(status="hidden")
    importer.refresh(source)
    assert services.upcoming("US") == [] and ExternalDay.objects.get().status == "hidden"
    ExternalDay.objects.update(status="active")
    ExternalSource.objects.update(enabled=False)
    assert services.upcoming("US") == []


def test_an_unapproved_organisation_loses_its_listing(on, serve, owner, org):
    add(owner, org)
    Organization.objects.filter(pk=org.pk).update(status="suspended")
    assert services.upcoming("US") == []


def test_changing_the_address_withdraws_the_old_days(on, serve, owner, org):
    add(owner, org)
    serve["text"] = feed_text(event("z", "Other feed day"))
    add(owner, org, "https://other.example.org/b.ics")
    assert [d.title for d in services.upcoming("US")] == ["Other feed day"]
    assert ExternalSource.objects.count() == 1


def test_removing_the_calendar_removes_its_days(on, serve, owner, org):
    add(owner, org)
    services.remove(owner, org)
    assert not ExternalSource.objects.exists() and not ExternalDay.objects.exists()


def test_adds_and_refreshes_are_rate_limited(on, serve, owner, org):
    for _try in range(5):
        add(owner, org)
    with pytest.raises(RuleError):
        add(owner, org)


def test_a_manual_refresh_waits_a_few_minutes(on, serve, owner, org):
    add(owner, org)
    with pytest.raises(RuleError):
        services.refresh_now(owner, org)
    ExternalSource.objects.update(last_try_at=None)
    org.refresh_from_db()
    assert services.refresh_now(owner, org)[1] == "ok"


def test_the_daily_run_reads_due_sources_once_and_cleans_up(on, serve, owner, org):
    add(owner, org)
    assert importer.due() == []  # read a moment ago
    ExternalSource.objects.update(last_try_at=None)
    assert importer.run_all()["ok"] == 1
    from datetime import timedelta

    from django.utils import timezone

    ExternalDay.objects.update(expires_at=timezone.now() - timedelta(days=31))
    assert importer.clean_up() == 1


def test_the_command_does_nothing_while_off(serve, owner, org, capsys):
    from django.core.management import call_command

    call_command("refresh_external_feeds")
    assert "off" in capsys.readouterr().out and serve["asked"] == []


def test_the_dashboard_offers_the_page_to_owners_only(client, on, serve, owner, org, coordinator):
    client.force_login(owner)
    page = client.get(reverse("orgs:dashboard", kwargs={"org": org.slug})).content.decode()
    assert reverse("external:feed", kwargs={"org": org.slug}) in page
    client.force_login(coordinator)
    page = client.get(reverse("orgs:dashboard", kwargs={"org": org.slug})).content.decode()
    assert reverse("external:feed", kwargs={"org": org.slug}) not in page


def test_the_page_posts_add_refresh_and_remove(client, on, serve, owner, org):
    client.force_login(owner)
    url = reverse("external:feed", kwargs={"org": org.slug})
    assert client.get(url).status_code == 200
    assert client.post(url, {"action": "save", "url": URL}).status_code == 302
    assert ExternalSource.objects.get().last_count == 1
    assert client.post(url, {"action": "remove"}).status_code == 302
    assert not ExternalSource.objects.exists()


def test_another_organisations_page_is_a_404(client, on, serve, owner, other_org):
    client.force_login(owner)
    assert client.get(reverse("external:feed", kwargs={"org": other_org.slug})).status_code == 404


# --- counting: the L3 gate only ---------------------------------------------------------------


def test_listed_days_count_toward_the_gate_and_never_toward_posted_days(
    on, serve, owner, org, monkeypatch
):
    serve["text"] = feed_text(*(event(str(i), f"Day {i}", 2 + i) for i in range(6)))
    add(owner, org)
    assert launch.Gates("US").days is True  # five are needed; six are listed from the calendar
    assert launch.Gates("IL").days is False  # M1: the other market gets nothing from it
    assert events.upcoming_count("US") == 0  # the posted-day count the L9 rule and businesses read
    assert openings._open_days().count() == 0


def test_the_gate_ignores_listed_days_when_the_setting_says_so(on, serve, owner, org, monkeypatch):
    from dataclasses import replace

    serve["text"] = feed_text(*(event(str(i), f"Day {i}", 2 + i) for i in range(6)))
    add(owner, org)
    monkeypatch.setattr(
        launch,
        "numbers",
        lambda: replace(launch.numbers.__wrapped__(), external_days_count_toward_gate=False),
    )
    assert launch.Gates("US").days is False


def test_no_model_outside_the_app_points_at_a_listed_day():
    """Hours, levels, sign-ups, notices and profiles can never reach an external day: no relation points at it from elsewhere."""
    for model in apps.get_models():
        if model._meta.app_label == "external":
            continue
        for field in model._meta.get_fields():
            related = getattr(field, "related_model", None)
            assert related not in (ExternalDay, ExternalSource) or field.auto_created, (
                model,
                field,
            )
