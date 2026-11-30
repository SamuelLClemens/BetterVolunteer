"""The estimated value of time (C10b): off until its switch, US members only, whole verified hours times the file's rate, shown as an estimate with its source; seen by an anonymous visitor, another member and the owner only where the Contributions part is, and never for a minor, an empty record or a market with no rate."""

import json

import pytest

from apps.profiles import sections, services, shareconfig, value
from apps.quests import minors

ME = "/en/profile/"
FIGURE = '<span class="stat-figure">$2,602</span>'  # 72 verified hours at $36.14, rounded down


def public_page(climber):
    services.set_visibility(climber, "public")
    return f"/en/u/{services.profile_for(climber).handle}/"


def test_nothing_is_shown_while_the_switch_is_off(client, climber):
    url = public_page(climber)
    assert shareconfig.value_enabled() is False  # the file ships OFF (legal item 538)
    for who in (None, climber):
        if who:
            client.force_login(who)
        assert "Estimated value" not in client.get(url).content.decode()
    assert "Estimated value" not in client.get(ME).content.decode()


def test_an_anonymous_visitor_another_member_and_the_owner_see_the_same_estimate(
    client, climber, walt, share_switch
):
    share_switch(value_enabled=True, value_of_time=_rates())
    url = public_page(climber)
    pages = [client.get(url).content.decode()]
    client.force_login(walt)
    pages.append(client.get(url).content.decode())
    client.force_login(climber)
    pages.append(client.get(url).content.decode())
    pages.append(client.get(ME).content.decode())
    for html in pages:
        assert FIGURE in html and "Estimated value of time" in html
        assert "Verified hours times $36.14, the Independent Sector estimate" in html
        assert "An estimate, not a payment, a donation or a tax figure." in html
        assert "The 2025 figure is preliminary." in html


def test_where_the_contributions_are_hidden_so_is_the_estimate(client, climber, walt, share_switch):
    share_switch(value_enabled=True, value_of_time=_rates())
    url = public_page(climber)
    sections.set_section(climber, sections.STATS, "only_me")
    assert "$2,602" not in client.get(url).content.decode()  # an anonymous visitor
    client.force_login(walt)
    assert "$2,602" not in client.get(url).content.decode()  # another member
    client.force_login(climber)
    assert FIGURE in client.get(ME).content.decode()  # the owner, on their own page


def test_a_private_profile_still_answers_like_an_unknown_handle(client, climber, share_switch):
    share_switch(value_enabled=True, value_of_time=_rates())
    handle = services.profile_for(climber).handle
    private = client.get(f"/en/u/{handle}/")
    unknown = client.get("/en/u/zzzzzzzzzz/")
    assert private.status_code == unknown.status_code == 404
    assert private.content == unknown.content


def test_the_view_and_its_mask_carry_the_estimate_only_with_the_contributions(
    climber, share_switch
):
    share_switch(value_enabled=True, value_of_time=_rates())
    profile = services.profile_for(climber)
    everything = services.build(profile)
    assert everything.value.figure == "$2,602"
    assert services.build(profile, frozenset({sections.NAME})).value is None
    assert services.mask(everything, frozenset({sections.NAME})).value is None
    assert services.mask(everything, frozenset({sections.STATS})).value == everything.value


def test_the_rule_is_hours_times_the_rate_rounded_down_and_names_its_source(climber, share_switch):
    share_switch(value_enabled=True, value_of_time=_rates(preliminary=False))
    estimate = value.estimate(climber, services.stats_for(climber))
    assert estimate.figure == "$2,602" and estimate.label == "Estimated value of time"
    assert "Independent Sector" in estimate.note and "2025" in estimate.note
    assert "preliminary" not in estimate.note  # the sentence is added only while the source says so


def test_a_market_without_a_rate_has_no_estimate(climber, share_switch, settings):
    share_switch(value_enabled=True, value_of_time=_rates())
    climber.country = "IL"
    assert value.estimate(climber, services.stats_for(climber)) is None
    climber.country = ""  # no market of their own: this deploy's, here the United States
    assert value.estimate(climber, services.stats_for(climber)).figure == "$2,602"
    settings.BV_COUNTRY = "IL"  # an Israel-only instance
    assert value.estimate(climber, services.stats_for(climber)) is None


def test_a_member_with_no_verified_hours_has_no_estimate(volunteer, share_switch):
    share_switch(value_enabled=True, value_of_time=_rates())
    assert value.estimate(volunteer, services.stats_for(volunteer)) is None


def test_a_minor_never_has_an_estimate(climber, share_switch, monkeypatch):
    share_switch(value_enabled=True, value_of_time=_rates())
    monkeypatch.setattr(minors, "is_minor", lambda user: True)
    assert value.estimate(climber, services.stats_for(climber)) is None


@pytest.mark.parametrize(
    "change",
    [
        {"rate": "0"},
        {"rate": "-3"},
        {"rate": "NaN"},
        {"rate": "Infinity"},
        {"rate": "abc"},
        {"year": True},
        {"year": "2025"},
        {"source": ""},
        {"note": None},
    ],
)
def test_a_rate_that_is_not_a_clean_positive_number_with_its_words_is_ignored(share_switch, change):
    share_switch(value_enabled=True, value_of_time=_rates(**change))
    assert shareconfig.rate_for("US") is None


def test_a_missing_entry_or_a_missing_key_is_ignored(share_switch):
    entry = _rates()["US"]
    entry.pop("note")
    share_switch(value_of_time={"US": entry, "IL": "oops"})
    assert shareconfig.rate_for("US") is None and shareconfig.rate_for("IL") is None
    assert shareconfig.rate_for("FR") is None


def test_the_data_file_is_a_draft_that_ships_every_switch_off_and_its_words_are_marked():
    data = json.loads(shareconfig.SOURCE.read_text(encoding="utf-8"))
    assert next(iter(data)) == "_status" and data["_status"] == "DRAFT: founder to confirm"
    assert not (data["card_enabled"] or data["linkedin_enabled"] or data["value_enabled"])
    entry = data["value_of_time"]["US"]
    marked = {str(word) for word in value.WORDING}
    assert {entry["label"], entry["note"], entry["preliminary_note"]} == marked


def _rates(**change):
    """The US entry as the data file holds it, with one thing changed for a test."""
    data = json.loads(shareconfig.SOURCE.read_text(encoding="utf-8"))
    return {"US": {**data["value_of_time"]["US"], **change}}
