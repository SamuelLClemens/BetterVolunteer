"""IM1: the Impact page and Year in volunteering are the member's own: a visitor is sent to log in, the panel on the profile is drawn for the owner alone, and the switch turns the pages into 404s."""

from datetime import date

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.hours.models import HourEntry

IMPACT, YEAR, ME = reverse("profiles:impact"), reverse("profiles:year"), reverse("profiles:me")


def test_a_visitor_is_sent_to_log_in_from_both_pages(client):
    for url in (IMPACT, YEAR, reverse("profiles:year_of", args=[2025])):
        response = client.get(url)
        assert response.status_code == 302 and "login" in response["Location"]


def test_the_pages_open_for_the_owner_uncached_and_not_indexed(client, climber):
    client.force_login(climber)
    for url in (IMPACT, YEAR):
        response = client.get(url)
        assert response.status_code == 200
        assert "no-store" in response["Cache-Control"] or "private" in response["Cache-Control"]
        assert response["X-Robots-Tag"] == "noindex, nofollow"
        assert 'name="robots" content="noindex, nofollow"' in response.content.decode()


def test_a_member_sees_only_their_own_figures(client, climber, walt):
    client.force_login(walt)  # Walt has no hours: Vera's 72 hours are nowhere on his pages
    html = client.get(IMPACT).content.decode() + client.get(YEAR).content.decode()
    assert '<span class="stat-figure">72</span>' not in html and "Vera" not in html
    assert "Your impact fills in as hours are verified" in html


def test_the_profile_draws_the_panel_for_the_owner_and_for_nobody_else(
    client, climber, public_vera, walt
):
    client.force_login(climber)
    assert 'id="impact-title"' in client.get(ME).content.decode()
    public = reverse("profiles:detail", kwargs={"handle": public_vera.handle})
    assert (
        'id="impact-title"' not in client.get(public).content.decode()
    )  # her own link: the visitor view
    client.force_login(walt)
    assert 'id="impact-title"' not in client.get(public).content.decode()
    client.logout()
    assert 'id="impact-title"' not in client.get(public).content.decode()


def test_the_year_pages_choose_a_year_and_refuse_a_silly_one(client, climber, org):
    client.force_login(climber)
    HourEntry.objects.create(
        user=climber, org=org, worked_on=date(2024, 5, 5), minutes=90, status="verified",
        decided_at=timezone.now(),
    )  # fmt: skip
    html = client.get(reverse("profiles:year_of", args=[2024])).content.decode()
    assert "1 h 30 min" in html and "May" in html
    assert client.get(reverse("profiles:year_of", args=[1999])).status_code == 404
    assert (
        client.get(reverse("profiles:year_of", args=[timezone.now().year + 1])).status_code == 404
    )
    assert "2024" in client.get(YEAR).content.decode()  # linked under Other years


def test_the_switch_turns_both_pages_and_the_panel_off(client, climber, impact_switch):
    impact_switch(panel_enabled=False)
    client.force_login(climber)
    assert client.get(IMPACT).status_code == 404 and client.get(YEAR).status_code == 404
    assert 'id="impact-title"' not in client.get(ME).content.decode()


def test_the_pages_carry_no_inline_style_or_script(client, climber):
    client.force_login(climber)
    for url in (IMPACT, YEAR, ME):
        html = client.get(url).content.decode()
        assert " style=" not in html and "<script>" not in html


@pytest.mark.parametrize("lang", ["he", "ar"])
def test_the_pages_open_in_a_right_to_left_language(client, climber, lang):
    client.force_login(climber)
    for name in ("profiles:impact", "profiles:year"):
        assert client.get(reverse(name).replace("/en/", f"/{lang}/", 1)).status_code == 200


def test_rolling_quests_back_does_not_hide_the_impact_pages(client, climber, monkeypatch):
    from apps.quests import minors  # noqa: PLC0415

    monkeypatch.setattr(minors, "may_use", lambda user: False)
    client.force_login(climber)
    assert client.get(IMPACT).status_code == 200 and client.get(YEAR).status_code == 200
    html = client.get(ME).content.decode()
    assert 'id="impact-title"' in html and "First steps" not in html.split('id="impact-title"')[1]
