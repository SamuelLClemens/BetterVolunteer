"""The rules of listing services: who may list, change and remove, what a listing must hold, what is cleaned and what is refused (owners and admins only; at most max_services; a way to reach the nonprofit; keys from the lists)."""

import pytest
from django.db import IntegrityError, transaction

from apps.gethelp import services
from apps.gethelp.models import HelpService

from .conftest import make_service

pytestmark = pytest.mark.django_db
GOOD = {
    "need": "food",
    "name": "Weekly food pantry",
    "summary": "Groceries for neighbours.",
    "phone": "5125550100",
}
NO_WAY = {"phone": "", "email": "", "website": "", "how_to_reach": ""}


@pytest.fixture(autouse=True)
def on(help_switch):
    help_switch(services_enabled=True)


@pytest.fixture
def clean(org):
    """`clean(**changes)`: the cleaned listing for GOOD with these changes."""
    return lambda **changes: services.clean_fields(org, {**GOOD, **changes})


@pytest.fixture
def refused(org):
    """`refused(**changes)`: the field errors reported for GOOD with these changes."""

    def check(**changes):
        with pytest.raises(services.Invalid) as bad:
            services.clean_fields(org, {**GOOD, **changes})
        return bad.value.errors

    return check


@pytest.mark.parametrize("role", ["owner", "admin"])
def test_owners_and_admins_list_a_service_in_the_nonprofits_own_words(org, role):
    row = services.add(org, role, {**GOOD, "name": f"Pantry of the {role}"})
    assert row.org == org and row.source == "nonprofit" and row.source_url == ""
    assert row.phone == "(512) 555-0100"  # ten digits are written the usual way
    assert not row.hidden


@pytest.mark.parametrize("role", ["coordinator", "staff", None])
def test_coordinators_staff_and_outsiders_change_nothing(org, role):
    row = make_service(org)
    for call in (
        lambda: services.add(org, role, GOOD),
        lambda: services.change(org, role, row.pk, GOOD),
        lambda: services.remove(org, role, row.pk),
    ):
        with pytest.raises(services.RuleError):
            call()
    assert HelpService.objects.count() == 1


def test_nothing_is_listed_while_the_switch_is_off(org, help_switch):
    help_switch(services_enabled=False)
    with pytest.raises(services.RuleError):
        services.add(org, "owner", GOOD)
    assert not services.listable(org)


def test_a_business_and_an_unapproved_nonprofit_list_nothing(org, other_org):
    with pytest.raises(services.RuleError):
        services.add(other_org, "owner", GOOD)  # a business
    org.status = "pending"
    with pytest.raises(services.RuleError):
        services.add(org, "owner", GOOD)
    assert not services.listable(other_org) and not services.listable(org)


def test_one_nonprofit_cannot_change_or_remove_another_ones_service(org, nonprofit_in):
    second = nonprofit_in("Second Pantry", "Austin")
    row = make_service(second)
    with pytest.raises(services.RuleError):
        services.change(org, "owner", row.pk, {**GOOD, "name": "Taken over"})
    with pytest.raises(services.RuleError):
        services.remove(org, "owner", row.pk)
    row.refresh_from_db()
    assert row.name == "Weekly food pantry"


def test_texts_are_plain_and_collapsed_and_an_all_capitals_name_is_a_sentence(clean):
    fields = clean(name="  <b>Weekly</b>   FOOD   PANTRY ", summary="FREE GROCERIES AND MEALS")
    assert "<" not in fields["name"] and "  " not in fields["name"]
    assert fields["summary"] == "Free groceries and meals"


def test_a_text_over_its_limit_is_refused_never_cut(clean, refused):
    errors = refused(
        name="x" * 81, summary="y" * 301, eligibility="z" * 301, how_to_reach="w" * 301
    )
    assert set(errors) == {"name", "summary", "eligibility", "how_to_reach"}
    assert "at most 80" in errors["name"]
    assert clean(name="x" * 80)["name"] == "x" * 80


def test_a_name_a_summary_and_a_need_are_required(refused):
    assert set(refused(name="", summary=" ", need="")) == {"name", "summary", "need"}
    assert "need" in refused(need="not-a-need")


def test_the_lists_hold_only_their_own_keys_and_come_back_in_the_files_order(clean, refused):
    fields = clean(languages=["es", "en"], access=["transit", "wheelchair"])
    assert fields["languages"] == ["en", "es"]
    assert fields["access"] == ["wheelchair", "transit"]
    assert "languages" in refused(languages=["en", "klingon"])
    assert "access" in refused(access=["wheelchair", "jetpack"])


@pytest.mark.parametrize(
    ("typed", "shown"),
    [
        ("5125550100", "(512) 555-0100"),
        ("(512) 555-0100", "(512) 555-0100"),
        ("+1 512 555 0100", "+1 512 555 0100"),
    ],
)
def test_a_phone_number_is_written_the_usual_way(clean, typed, shown):
    assert clean(phone=typed)["phone"] == shown


def test_a_phone_number_that_is_not_one_is_refused(refused):
    assert "phone" in refused(phone="call us")
    assert "phone" in refused(phone="12345")


def test_an_email_is_lower_cased_and_a_mailbox_nobody_reads_is_refused(clean, refused):
    assert clean(email="Info@Pantry.Example.ORG")["email"] == "info@pantry.example.org"
    assert "email" in refused(email="no-reply@pantry.example.org")
    assert "email" in refused(email="not an address")


@pytest.mark.parametrize(
    ("typed", "kept"),
    [
        ("pantry.example.org/hours", "https://pantry.example.org/hours"),
        ("http://pantry.example.org", "http://pantry.example.org"),
        ("HTTPS://Pantry.Example.ORG/Help?lang=es#top", "https://pantry.example.org/Help?lang=es"),
    ],
)
def test_a_web_page_gets_a_scheme_and_loses_its_fragment(clean, typed, kept):
    assert clean(website=typed)["website"] == kept


@pytest.mark.parametrize(
    "typed",
    [
        "javascript:alert(1)",
        "ftp://pantry.example.org",
        "https://user:secret@pantry.example.org",
        "https://pantry.example.org/a b",
        "https://127.0.0.1/",
        "https://localhost/",
        "https://pantry.example.org/" + "a" * 200,
    ],
)
def test_an_address_that_is_not_a_public_web_page_is_refused(refused, typed):
    assert "website" in refused(website=typed)


def test_a_hebrew_path_is_stored_percent_encoded(clean):
    url = clean(website="https://example.org.il/שירותים")["website"]
    assert url.startswith("https://example.org.il/%D7%A9") and url.isascii()


def test_a_listing_must_say_how_to_reach_the_nonprofit(clean, refused):
    errors = refused(**NO_WAY)
    assert list(errors) == [""] and "at least one way" in errors[""]
    ways = (
        {"phone": "5125550100"},
        {"email": "hello@pantry.example.org"},
        {"website": "pantry.example.org"},
        {"how_to_reach": "Walk in"},
    )
    for way in ways:  # any one of the four is enough
        assert clean(**{**NO_WAY, **way})
    assert "" not in refused(
        **{**NO_WAY, "phone": "12"}
    )  # a wrong number says that, not "add a way"


def test_a_nonprofit_lists_at_most_max_services(org, help_switch):
    help_switch(max_services=2)
    services.add(org, "owner", {**GOOD, "name": "One"})
    services.add(org, "owner", {**GOOD, "name": "Two"})
    with pytest.raises(services.RuleError) as full:
        services.add(org, "owner", {**GOOD, "name": "Three"})
    assert "up to 2" in str(full.value)
    services.remove(org, "owner", HelpService.objects.get(name="One").pk)
    assert services.add(org, "owner", {**GOOD, "name": "Three"})


def test_a_name_is_used_once_by_a_nonprofit_whatever_its_case(org, nonprofit_in):
    services.add(org, "owner", GOOD)
    with pytest.raises(services.Invalid) as twice:
        services.add(org, "admin", {**GOOD, "name": "WEEKLY FOOD PANTRY"})
    assert "name" in twice.value.errors
    services.add(
        nonprofit_in("Second Pantry", "Austin"), "owner", GOOD
    )  # another nonprofit may use it
    with (
        pytest.raises(IntegrityError),
        transaction.atomic(),
    ):  # the table's own constraint, if two saves race
        HelpService.objects.create(org=org, need="food", name="Weekly food pantry", summary="x")


def test_a_row_staff_copied_becomes_the_nonprofits_own_words_when_it_changes_it(org):
    row = make_service(org, source="public", source_url="https://register.example.org/entry/7")
    changed = services.change(org, "admin", row.pk, {**GOOD, "summary": "Our own words."})
    assert changed.source == "nonprofit" and changed.source_url == ""
    assert changed.summary == "Our own words."


def test_a_service_can_keep_its_own_name_when_it_changes(org):
    row = services.add(org, "owner", GOOD)
    services.change(org, "owner", row.pk, {**GOOD, "summary": "Changed."})
    assert HelpService.objects.get(pk=row.pk).summary == "Changed."


def test_removing_a_service_deletes_it_and_a_second_try_says_so(org):
    row = services.add(org, "owner", GOOD)
    services.remove(org, "owner", row.pk)
    assert not HelpService.objects.exists()
    with pytest.raises(services.RuleError):
        services.remove(org, "owner", row.pk)
