"""Profile pages: private by default; the owner's own page; a public page for anyone with the link (with Open Graph tags that name no email or place); 404 for everyone else; and a visibility choice only the owner can make."""

import re

import pytest
from django.urls import reverse

from apps.profiles import services
from apps.profiles.models import Profile

ME, CHOOSE = "/en/profile/", "/en/profile/visibility/"


def profile_url(profile, lang="en"):
    return f"/{lang}/u/{profile.handle}/"


def meta(html, prop):
    found = re.search(rf'<meta (?:property|name)="{re.escape(prop)}" content="([^"]*)"', html)
    return found.group(1) if found else None


def test_the_own_profile_needs_a_sign_in(client):
    response = client.get(ME)
    assert response.status_code == 302 and response["Location"].startswith("/en/login/")


def test_a_new_member_sees_a_private_profile_that_names_the_next_step(client, volunteer):
    client.force_login(volunteer)
    html = client.get(ME).content.decode()
    assert "Your profile fills in as hours are verified" in html
    assert reverse("hours:new") in html and reverse("events:list") in html
    assert "Choose who sees your profile" in html and "Now: only you see your profile." in html
    assert 'value="suggested"' in html and 'value="keep"' in html  # the first-run step (PV1b)
    assert "Your profile is private" in html and "share-card" not in html
    assert "noindex" in html and "og:title" not in html
    assert services.profile_for(volunteer).visibility == "private"


def test_the_header_shows_the_level_the_thermometer_and_the_tiles(client, climber):
    client.force_login(climber)
    html = client.get(ME).content.decode()
    assert "Blueberry level Better Volunteer" in html and "Level 4, Blueberry" in html
    assert "h to " in html and 'class="thermo-wide level-5"' in html
    assert '<progress class="thermo"' in html
    for label in ("Verified hours", "Days volunteered", ">Nonprofit<", "Cause"):
        assert label in html
    assert '<span class="stat-figure">72</span>' in html


def test_leaving_out_what_is_not_built_yet(client, climber):
    client.force_login(climber)
    html = client.get(ME).content.decode()
    for word in ("Reviews written", "invited", "donated", "Estimated value"):
        assert word not in html
    assert (
        'aria-labelledby="endorse-title"' not in html
    )  # the part is named in "Who can see each part" (PV1b), not drawn


def test_no_inline_style_or_script_on_any_profile_page(client, climber, public_vera):
    client.force_login(climber)
    own = client.get(ME).content.decode()
    other = client.get(profile_url(public_vera)).content.decode()
    for html in (own, other):
        assert "style=" not in html.replace("<style", "") and "<script" not in html.replace(
            "<script src=", ""
        )


def test_the_badge_goal_names_the_next_step_for_the_owner_only(client, climber, walt):
    client.force_login(climber)
    assert (
        "Volunteer in 4 weeks in a row to earn Regular, Bronze." in client.get(ME).content.decode()
    )
    services.set_visibility(climber, "public")
    client.logout()
    assert (
        "No badges yet"
        not in client.get(profile_url(services.profile_for(climber))).content.decode()
    )


def test_a_consecutive_run_earns_a_badge_shown_on_the_page(client, volunteer, org):
    from datetime import timedelta

    from django.utils import timezone

    from apps.hours.models import HourEntry

    today = timezone.now().date()
    for week in range(5):
        HourEntry.objects.create(
            user=volunteer,
            org=org,
            worked_on=today - timedelta(weeks=week),
            minutes=90,
            status="verified",
            decided_at=timezone.now(),
        )
    client.force_login(volunteer)
    html = client.get(ME).content.decode()
    assert "Regular" in html and "Bronze" in html and "Longest weekly run: 5 weeks in a row" in html


# --- Who may open /u/<handle>/ ---------------------------------------------------------------------


def test_a_private_profile_is_a_404_for_a_visitor_and_for_another_member(client, volunteer, walt):
    profile = services.profile_for(volunteer)
    assert client.get(profile_url(profile)).status_code == 404
    client.force_login(walt)
    assert client.get(profile_url(profile)).status_code == 404


def test_the_owner_opens_their_private_page_with_a_note_that_only_they_see_it(client, volunteer):
    profile = services.profile_for(volunteer)
    client.force_login(volunteer)
    response = client.get(profile_url(profile))
    html = response.content.decode()
    assert response.status_code == 200 and "Only you can see this page" in html
    assert "og:title" not in html and "visibility-title" not in html  # no controls on this page


def test_a_public_profile_opens_for_a_visitor_without_a_sign_in(client, climber):
    services.set_visibility(climber, "public")
    profile = services.profile_for(climber)
    response = client.get(profile_url(profile))
    html = response.content.decode()
    assert response.status_code == 200
    assert "Vera" in html and "Blueberry level Better Volunteer" in html
    assert "visibility-title" not in html and "Share your profile" not in html
    assert "Request an invitation" in html
    assert response["X-Robots-Tag"] == "noindex, nofollow" and 'name="robots"' in html
    assert "no-store" in response["Cache-Control"] or "no-cache" in response["Cache-Control"]


def test_a_public_page_never_shows_an_email_address_or_where_or_when(client, climber, org):
    services.set_visibility(climber, "public")
    html = client.get(profile_url(services.profile_for(climber))).content.decode()
    assert "example.com" not in html and "vera@" not in html
    assert org.name not in html and "Austin" not in html


def test_a_member_reads_another_members_public_page_and_is_offered_a_volunteer_day(
    client, walt, public_vera
):
    client.force_login(walt)
    html = client.get(profile_url(public_vera)).content.decode()
    assert "Find a volunteer day" in html and "Join and become" not in html


def test_going_private_again_withdraws_the_page_at_once(client, volunteer, public_vera):
    assert client.get(profile_url(public_vera)).status_code == 200
    services.set_visibility(volunteer, "private")
    assert client.get(profile_url(public_vera)).status_code == 404


def test_an_unknown_handle_is_a_404(client, volunteer):
    client.force_login(volunteer)
    assert client.get("/en/u/zzzzzzzzzz/").status_code == 404


def test_the_link_preview_tags_name_the_member_the_level_and_the_hours(client, climber):
    services.set_visibility(climber, "public")
    profile = services.profile_for(climber)
    html = client.get(profile_url(profile)).content.decode()
    assert meta(html, "og:title") == "Vera on Better Volunteer"
    assert (
        meta(html, "og:description")
        == "Blueberry level Better Volunteer. Verified volunteer hours: 72."
    )
    assert meta(html, "og:url") == f"http://testserver{profile_url(profile)}"
    assert meta(html, "og:type") == "profile" and meta(html, "twitter:card") == "summary"
    image = meta(html, "og:image")
    assert image.startswith("http://testserver/static/") and image.endswith(".png")
    assert meta(html, "og:image:width") == "200" and meta(html, "og:image:alt")
    assert "<title>Vera on Better Volunteer</title>" in html


def test_a_name_with_markup_is_escaped_in_the_preview(client, django_user_model):
    user = django_user_model.objects.create_user("odd@example.com", display_name='Ann "<b>&</b>"')
    services.set_visibility(user, "public")
    html = client.get(profile_url(services.profile_for(user))).content.decode()
    assert "<b>&</b>" not in html
    assert meta(html, "og:title") == "Ann &quot;&lt;b&gt;&amp;&lt;/b&gt;&quot; on Better Volunteer"


def test_a_member_with_no_name_is_a_better_volunteer(client, django_user_model):
    user = django_user_model.objects.create_user("nameless@example.com")
    services.set_visibility(user, "public")
    html = client.get(profile_url(services.profile_for(user))).content.decode()
    assert meta(html, "og:title") == "A Better Volunteer on Better Volunteer"
    assert "A Better Volunteer" in html


# --- Choosing who sees it --------------------------------------------------------------------------


def test_choosing_needs_a_sign_in_and_changes_nothing_without_one(client, volunteer):
    response = client.post(CHOOSE, {"visibility": "public"})
    assert response.status_code == 302 and response["Location"].startswith("/en/login/")
    assert Profile.objects.count() == 0


def test_choosing_is_post_only(client, volunteer):
    client.force_login(volunteer)
    assert client.get(CHOOSE).status_code == 405


def test_the_owner_goes_public_and_gets_a_link_and_a_share_card(client, climber):
    client.force_login(climber)
    response = client.post(CHOOSE, {"visibility": "public"}, follow=True)
    html = response.content.decode()
    assert response.redirect_chain[-1][0] == ME
    assert "Your profile is public: anyone with the link can see it." in html
    handle = services.profile_for(climber).handle
    assert f'value="http://testserver/en/u/{handle}/"' in html and 'class="share-card' in html
    assert "Verified volunteer hours: 72" in html and "h to " in html
    assert 'class="chip aud-public"' in html and 'class="chip aud-only_me"' not in html


def test_the_owner_goes_back_to_private(client, volunteer, public_vera):
    client.force_login(volunteer)
    html = client.post(CHOOSE, {"visibility": "private"}, follow=True).content.decode()
    assert "Your profile is private: only you can see it." in html
    assert services.profile_for(volunteer).visibility == "private"


@pytest.mark.parametrize("bad", ["", "friends", "PUBLIC"])
def test_another_value_is_refused_with_a_message_and_changes_nothing(client, volunteer, bad):
    client.force_login(volunteer)
    html = client.post(CHOOSE, {"visibility": bad}, follow=True).content.decode()
    assert "Choose who can see your profile." in html
    assert services.profile_for(volunteer).visibility == "private"


def test_one_member_choosing_cannot_change_another_members_profile(client, volunteer, walt):
    services.profile_for(volunteer)
    client.force_login(walt)
    client.post(CHOOSE, {"visibility": "public", "user": volunteer.pk, "handle": "x"})
    assert services.profile_for(volunteer).visibility == "private"
    assert services.profile_for(walt).visibility == "public"


# --- Navigation, the home bar and right-to-left ----------------------------------------------------


def test_the_member_navigation_now_links_to_the_profile(client, volunteer):
    client.force_login(volunteer)
    html = client.get("/en/home/").content.decode()
    assert f'href="{ME}"' in html


def test_the_home_page_draws_the_same_compact_thermometer(client, climber):
    client.force_login(climber)
    html = client.get("/en/home/").content.decode()
    assert '<progress class="thermo"' in html and "h to " in html
    assert "profiles/thermo" in html


@pytest.mark.parametrize("code", ["he", "ar"])
def test_the_profile_lays_out_right_to_left(client, climber, public_vera, code):
    client.force_login(climber)
    assert f'<html lang="{code}" dir="rtl">' in client.get(f"/{code}/profile/").content.decode()
    assert client.get(profile_url(public_vera, code)).status_code == 200
