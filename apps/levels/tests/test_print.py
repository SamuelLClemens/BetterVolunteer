"""Printed card (P1): who sees the name, replaced cards, the print page, the switch."""

import pytest
from django.urls import reverse

from apps.core import paper
from apps.events.models import SignUp
from apps.events.tests.conftest import make_day
from apps.levels import printcard, services
from apps.levels.models import CardReissue
from apps.levels.tests.conftest import give_hours

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def on(monkeypatch):
    monkeypatch.setattr(paper, "settings", lambda: paper.Settings(card_print_enabled=True))


def token_of(user):
    return printcard.make_token(services.card_for(user))


def test_team_member_of_the_orgs_day_sees_the_name(volunteer, coordinator, org):
    volunteer.display_name = "Vera Voss"
    volunteer.save()
    SignUp.objects.create(event=make_day(org), user=volunteer)
    seen = printcard.check(token_of(volunteer), coordinator)
    assert seen.valid and seen.name == "Vera Voss" and seen.active is False


def test_team_member_sees_the_name_for_a_member_with_hours(volunteer, coordinator, org):
    give_hours(volunteer, org, 2)
    assert printcard.check(token_of(volunteer), coordinator).team_view


def test_anyone_else_sees_only_valid_and_level(volunteer, coordinator, org, stranger):
    volunteer.display_name = "Vera Voss"
    volunteer.save()
    SignUp.objects.create(event=make_day(org), user=volunteer)
    for viewer in (None, stranger):
        seen = printcard.check(token_of(volunteer), viewer)
        assert seen.valid and seen.name is None and seen.active is None and seen.level


def test_team_member_of_another_org_and_without_a_link_see_no_name(
    volunteer, coordinator, org, owner, other_org
):
    # same organisation, but the member never joined a day or logged hours there
    assert printcard.check(token_of(volunteer), coordinator).name is None
    give_hours(volunteer, org, 2)
    # the other organisation's owner has no link to this member
    assert printcard.check(token_of(volunteer), other_org.memberships.first().user).name is None


def test_reissue_makes_the_old_card_read_replaced(volunteer):
    old = token_of(volunteer)
    card = services.card_for(volunteer)
    number = card.number
    printcard.reissue(card, volunteer)
    card.refresh_from_db()
    assert card.number == number and card.version == 2
    assert printcard.check(old).status == "replaced"
    assert printcard.check(token_of(volunteer)).valid
    assert CardReissue.objects.get().replaced_version == 1


def test_forged_and_short_token_are_invalid(volunteer):
    assert printcard.check("nonsense").status == "invalid"
    assert printcard.check(token_of(volunteer)[:-2] + "xx").status == "invalid"
    assert printcard.check("").status == "invalid"


def test_the_business_token_is_not_a_print_token(volunteer):
    business = services.make_token(services.card_for(volunteer))
    assert printcard.check(business).status == "invalid"


def test_scan_page_codes_and_no_email(client, volunteer, coordinator, org):
    volunteer.display_name = "Vera Voss"
    volunteer.save()
    give_hours(volunteer, org, 2)
    url = reverse("card_print_check", args=[token_of(volunteer)])
    anonymous = client.get(url)
    assert anonymous.status_code == 200 and b"Vera Voss" not in anonymous.content
    client.force_login(coordinator)
    team = client.get(url)
    assert b"Vera Voss" in team.content and b"@" not in team.content
    assert "noindex" in team["X-Robots-Tag"]
    printcard.reissue(services.card_for(volunteer), volunteer)
    assert client.get(url).status_code == 410
    assert client.get(reverse("card_print_check", args=["junk"])).status_code == 400


def test_print_page_needs_sign_in_and_holds_no_name_or_hours(client, volunteer, org):
    volunteer.display_name = "Vera Voss"
    volunteer.save()
    give_hours(volunteer, org, 2)
    assert client.get(reverse("levels:card_print")).status_code == 302
    client.force_login(volunteer)
    for layout in ("card", "sheet"):
        page = client.get(reverse("levels:card_print"), {"layout": layout})
        text = page.content.decode()
        assert page.status_code == 200 and "<svg" in text
        assert "Vera Voss" not in text.split('class="section print-area')[1]
        assert text.count('class="print-face') == (4 if layout == "sheet" else 1)


def test_member_reissues_by_post_only(client, volunteer):
    client.force_login(volunteer)
    assert client.get(reverse("levels:card_reissue")).status_code == 405
    assert client.post(reverse("levels:card_reissue")).status_code == 302
    assert services.card_for(volunteer).version == 2


def test_switch_off_hides_everything(client, monkeypatch, volunteer):
    monkeypatch.setattr(paper, "settings", lambda: paper.Settings())
    client.force_login(volunteer)
    assert client.get(reverse("levels:card_print")).status_code == 404
    assert client.post(reverse("levels:card_reissue")).status_code == 404
    assert client.get(reverse("card_print_check", args=[token_of(volunteer)])).status_code == 404
