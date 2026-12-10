"""BVA-06: a button inside an empty state keeps its own colour (the link colour on the blue fill read 3.48 to 1 in the light theme and 1.61 to 1 in the dark one), and the waiting list asks a volunteer for five answers, not seven."""

from pathlib import Path

from django.urls import reverse

ROOT = Path(__file__).resolve().parents[3]


def css(path):
    return (ROOT / path).read_text(encoding="utf-8")


def test_a_link_rule_in_an_empty_state_never_reaches_a_button():
    sheet = css("static/css/components.css")
    assert ".empty a:not(.btn) {" in sheet
    assert ".empty a {" not in sheet


def test_the_waiting_list_hides_the_organisation_fields_for_a_volunteer_only_in_css(client, db):
    page = client.get(reverse("waitlist:join")).content.decode()
    # Both fields stay in the form (a nonprofit or business sees them); only a style hides them while the door is Volunteer.
    assert 'id="id_org_name"' in page and 'id="id_org_number"' in page
    sheet = css("apps/waitlist/static/waitlist/waitlist.css")
    assert '#id_door option[value="member"]:checked' in sheet
    assert ".field:has(#id_org_name)" in sheet and ".field:has(#id_org_number)" in sheet
