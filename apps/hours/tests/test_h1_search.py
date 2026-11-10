"""H1 tests, the one search on the Log hours page: joined nonprofits and the visitor's register (one country at a time, M1), in English and Hebrew, who may use it, and the note's tick."""

import pytest
from django.urls import reverse

from apps.hours import selfreport
from apps.hours.models import HourEntry, SelfReportedHours
from apps.orgs.models import RegistryClaim, RegistryEntry, RegistryKind, RegistryStatus
from apps.orgs.registry import listing

from .conftest import FOOD_BANK, claim_for, log_hours, yesterday

pytestmark = pytest.mark.usefixtures("us_registry", "il_registry")

IL_AMUTA = "589990019"  # 'עמותת דוגמה (ע"ר)' / "Example Association (R.A.)"


def look(client, text, market="US"):
    client.cookies["bv_market"] = market  # the visitor's choice with the country switch
    return client.get(reverse("hours:new"), {"q": text})


def found(client, text, market="US"):
    """(names of the joined nonprofits, register numbers of the unclaimed entries) one search returns in one market."""
    context = look(client, text, market).context
    return [org.name for org in context["joined"]], [e.identifier for e in context["entries"]]


def hebrew_entry(identifier, name, alt=""):
    return RegistryEntry.objects.create(
        country="IL", identifier=identifier, name=name, name_alt=alt, city="חיפה",
        status=RegistryStatus.ACTIVE, kind=RegistryKind.ASSOCIATION, loaded_at="2026-10-01",
    )  # fmt: skip


@pytest.fixture
def signed_in(client, volunteer):
    client.force_login(volunteer)
    return client


# --- One search finds both kinds, in both languages -----------------------------------------------------


def test_one_search_finds_a_joined_nonprofit_and_an_unclaimed_entry(signed_in, org):
    claim_for(org)  # City Shelter joined with the register's "Example Food Bank Inc"
    joined, entries = found(signed_in, "example")
    assert joined == ["City Shelter"]  # by the register's name for it
    assert entries == [
        "990000002"
    ]  # Youth League (US); the Israeli Association is the other country's
    assert FOOD_BANK not in entries  # claimed: it shows once, as the nonprofit
    assert found(signed_in, "shelter") == (["City Shelter"], [])  # by its own name


def test_the_hebrew_name_finds_the_israeli_entry_and_the_english_one_too(signed_in):
    assert found(signed_in, "עמותת דוגמה", "IL") == ([], [IL_AMUTA])  # the name column
    assert found(signed_in, "Association", "IL") == ([], [IL_AMUTA])  # the other-language column
    assert found(signed_in, "דוגמה Example", "IL") == ([], [IL_AMUTA])  # a word in each, one entry


def test_a_joined_nonprofit_is_found_by_its_hebrew_register_name(signed_in, org):
    org.country = "IL"
    org.save()
    RegistryClaim.objects.create(
        org=org, country="IL", identifier=IL_AMUTA, state="matched",
        official_name='עמותת דוגמה (ע"ר)', official_name_alt="Example Association (R.A.)",
    )  # fmt: skip
    assert found(signed_in, "דוגמה", "IL") == (
        ["City Shelter"],
        [],
    )  # the entry is now the nonprofit
    assert found(signed_in, "Example Association", "IL") == (["City Shelter"], [])


def test_the_number_finds_either_kind_with_or_without_dashes(signed_in, org):
    claim_for(org)
    assert found(signed_in, "99-0000001") == (["City Shelter"], [])
    assert found(signed_in, "990000002") == ([], ["990000002"])
    assert found(signed_in, "58-999001-9") == (
        [],
        [],
    )  # an Israeli number in the United States market
    assert found(signed_in, "58-999001-9", "IL") == ([], [IL_AMUTA])
    assert found(signed_in, "990000002", "IL") == ([], [])  # and an EIN in Israel's


@pytest.mark.parametrize("typed", ["שלום", "שלומ", "ילדים", "ילדימ", "לדים שלו"])
def test_hebrew_final_letters_are_the_same_letters_in_the_search(signed_in, typed):
    hebrew_entry("589990035", "עמותת שלום ילדים")
    assert found(signed_in, typed, "IL") == ([], ["589990035"])


def test_a_register_name_written_with_ordinary_letters_is_found_by_the_final_form(signed_in):
    hebrew_entry("589990043", "עמותת שלומי ילדימ")  # a stored name that never used the final form
    assert found(signed_in, "ילדים", "IL") == ([], ["589990043"])


@pytest.mark.parametrize("typed", ['ע"ר', "ע~ר", "ע״ר", "(ע~ר)"])
def test_the_registers_tilde_and_the_quote_marks_are_one_thing(signed_in, typed):
    hebrew_entry("589990051", "עמותת הגן ע~ר")  # a name as an older load left it
    assert found(signed_in, typed, "IL") == ([], [IL_AMUTA, "589990051"])  # both read ע"ר the same


def test_the_markets_register_is_capped_and_the_other_one_is_never_mixed_in(signed_in):
    RegistryEntry.objects.bulk_create(
        RegistryEntry(
            country="US", identifier=f"97000{n:04d}", name=f"Alpha Aid {n:02d}", city="Austin, TX",
            status=RegistryStatus.ACTIVE, kind=RegistryKind.PUBLIC_CHARITY, loaded_at="2026-10-01",
        )
        for n in range(25)
    )  # fmt: skip
    hebrew_entry("589990060", "עמותת אלפא", "Alpha Association")
    context = look(signed_in, "alpha").context
    assert [e.country for e in context["entries"]] == ["US"] * listing.EACH and context["more"]
    context = look(signed_in, "alpha", "IL").context
    assert [e.identifier for e in context["entries"]] == ["589990060"] and not context["more"]


def test_only_active_entries_and_short_text_are_searched(signed_in):
    assert found(signed_in, "589990027") == ([], [])  # struck off
    page = look(signed_in, "ex").content.decode()
    assert "Type at least three letters" in page and found(signed_in, "ex") == ([], [])
    page = look(signed_in, "zzzzzz").content.decode()
    assert "Nothing found" in page


def test_a_search_that_runs_out_of_time_says_so_and_keeps_what_it_found(
    signed_in, monkeypatch, org
):
    claim_for(org)
    real = listing._run

    def slow_register(querysets, limit):
        if querysets[0].model is RegistryEntry:
            raise listing.Slow
        return real(querysets, limit)

    monkeypatch.setattr(listing, "_run", slow_register)
    response = look(signed_in, "example")
    assert "took too long" in response.content.decode()
    assert response.context["entries"] == [] and [o.name for o in response.context["joined"]] == [
        "City Shelter"
    ]


# --- What the page links to ---------------------------------------------------------------------------


def test_each_result_opens_its_own_way_in(signed_in, org):
    claim_for(org)
    page = look(signed_in, "example").content.decode()
    assert f'href="{reverse("hours:new")}?org={org.slug}"' in page and "On Better Volunteer" in page
    note_page = reverse("hours:self_report", kwargs={"country": "US", "number": "990000002"})
    assert f'href="{note_page}"' in page and "Not on Better Volunteer yet" in page
    context = look(signed_in, "example").context
    assert {e.country for e in context["entries"]} == {
        "US"
    }  # the other country's entry is not listed


def test_a_chosen_nonprofit_shows_the_form_with_the_nonprofit_carried(signed_in, org):
    page = signed_in.get(reverse("hours:new"), {"org": org.slug}).content.decode()
    assert "City Shelter" in page and "Choose a different nonprofit" in page
    assert f'name="org" value="{org.pk}"' in page and "<select" not in page.split("<form")[1]
    assert "hours-q" not in page  # no search once one is chosen


def test_a_business_or_unknown_slug_falls_back_to_the_search(signed_in, other_org):
    for slug in (other_org.slug, "nobody"):
        page = signed_in.get(reverse("hours:new"), {"org": slug}).content.decode()
        assert 'id="hours-q"' in page


def test_nonprofits_logged_with_before_are_one_tap_when_nothing_is_typed(signed_in, org, volunteer):
    assert (
        "Where you logged hours before" not in signed_in.get(reverse("hours:new")).content.decode()
    )
    log_hours(volunteer, org)
    page = signed_in.get(reverse("hours:new")).content.decode()
    assert "Where you logged hours before" in page and f"?org={org.slug}" in page


def test_logging_through_the_chosen_nonprofit_still_creates_waiting_hours(
    signed_in, org, volunteer
):
    data = {"org": org.pk, "worked_on": yesterday().isoformat(), "start": "09:00", "end": "10:30"}
    assert signed_in.post(reverse("hours:new"), data).status_code == 302
    entry = HourEntry.objects.get()
    assert (entry.org, entry.minutes) == (org, 90)


# --- Who may use it -----------------------------------------------------------------------------------


def test_anonymous_people_get_no_search_and_no_data(client, org):
    claim_for(org)
    response = client.get(reverse("hours:new"), {"q": "example"})
    assert response.status_code == 302 and response["Location"].startswith("/en/login/")
    assert "Example" not in response.content.decode()
    assert client.post(reverse("hours:new"), {"org": org.pk}).status_code == 302
    assert HourEntry.objects.count() == 0


def test_the_search_shows_every_signed_in_person_the_same_public_register_facts(
    client, org, stranger
):
    claim_for(org)
    client.force_login(stranger)  # owner of another organization: no more and no less than anyone
    # The visitor's market is the United States (nothing chosen): only its list is searched (L5a, M1).
    assert found(client, "example") == (["City Shelter"], ["990000002"])


# --- The tick ----------------------------------------------------------------------------------------


def test_the_note_page_offers_the_tick_ticked_and_keeps_the_choice(signed_in, volunteer):
    page_url = reverse("hours:self_report", kwargs={"country": "US", "number": FOOD_BANK})
    html = signed_in.get(page_url).content.decode()
    assert "Send to the team when it joins" in html and 'name="send_on_join"' in html
    assert "checked" in html.split('name="send_on_join"')[1].split(">")[0]
    data = {"worked_on": yesterday().isoformat(), "minutes": "60"}
    signed_in.post(page_url, {**data, "send_on_join": "on"})
    signed_in.post(page_url, {**data, "minutes": "90"})  # the box left unticked
    assert list(
        SelfReportedHours.objects.order_by("minutes").values_list("send_on_join", flat=True)
    ) == [True, False]


def test_a_note_defaults_to_sending_and_the_export_says_so(volunteer):
    row = selfreport.report(volunteer, "US", FOOD_BANK, yesterday(), 60)
    assert row.send_on_join is True and HourEntry._meta.get_field("noted_on").null
    assert selfreport.export(volunteer)[0]["send_on_join"] is True
