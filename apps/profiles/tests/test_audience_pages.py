"""Profile pages under the one rule (PV1): for each audience and each viewer of section 19 the page opens or answers 404; each section is drawn only for those who may see it; the link preview and the owner's own link show what a visitor sees; a minor's profile never opens to a visitor; a profile our team hid opens to its owner alone."""

import re

import pytest
from django.test import Client
from django.urls import reverse

from apps.audience.models import AUDIENCES, CHOSEN, CONNECTIONS, ONLY_ME, PUBLIC
from apps.audience.tests.conftest import SEES, VIEWERS
from apps.profiles import sections, services
from apps.profiles.models import MemberSkill
from apps.quests import minors
from apps.safety.models import HideLine

from .conftest import give_hours, share


def url(profile):
    return reverse("profiles:detail", kwargs={"handle": profile.handle})


def html_for(viewer, address):
    client = Client()
    if viewer.is_authenticated:
        client.force_login(viewer)
    response = client.get(address)
    return response.status_code, response.content.decode()


@pytest.fixture
def split(world, org):
    """Iris's profile is Public, her Contributions are for Connections, her Skills for her list Family and her Endorsements for her alone; she has hours and a declared skill."""
    give_hours(world.owner, org, 10)
    MemberSkill.objects.create(user=world.owner, skill="teamwork")
    profile = share(world, PUBLIC)
    sections.set_section(world.owner, sections.STATS, CONNECTIONS)
    sections.set_section(world.owner, sections.SKILLS, CHOSEN, [world.family.pk])
    sections.set_section(world.owner, sections.ENDORSEMENTS, ONLY_ME)
    return profile


@pytest.mark.parametrize("viewer", VIEWERS)
@pytest.mark.parametrize("audience", [code for code, _label in AUDIENCES])
def test_the_page_opens_for_exactly_the_viewers_of_its_audience(world, viewer, audience):
    profile = share(world, audience)
    status, _html = html_for(world.viewers[viewer], url(profile))
    assert status == (200 if audience in SEES[viewer] else 404)


def test_each_section_follows_its_own_audience_or_the_profiles(world, split):
    rest = sections.ALL - {sections.STATS, sections.SKILLS, sections.ENDORSEMENTS}
    expected = dict.fromkeys(("visitor", "member", "employer", "nonprofit", "staff"), rest)
    expected |= {
        "connection": rest | {sections.STATS},
        "listed": rest | {sections.STATS, sections.SKILLS},
        "owner": sections.ALL,
    }
    for name in VIEWERS:
        assert sections.visible(world.viewers[name], split) == expected[name], name


@pytest.mark.parametrize(
    ("viewer", "tiles", "skills"),
    [
        ("visitor", False, False),
        ("staff", False, False),
        ("nonprofit", False, False),
        ("connection", True, False),
        ("listed", True, True),
    ],
)
def test_the_page_draws_only_the_sections_the_viewer_may_see(world, split, viewer, tiles, skills):
    status, html = html_for(world.viewers[viewer], url(split))
    assert status == 200 and "Iris" in html and 'class="profile-level"' in html
    assert ('id="tiles-title"' in html, 'id="skills-title"' in html) == (tiles, skills)
    assert "Verified volunteer hours" not in re.search(r'og:description" content="[^"]*', html)[0]


def test_a_private_profile_with_one_public_section_shows_that_section_alone(world, org):
    give_hours(world.owner, org, 10)
    profile = share(world, ONLY_ME)
    sections.set_section(world.owner, sections.LEVEL, PUBLIC)
    status, html = html_for(world.visitor, url(profile))
    assert status == 200 and 'class="profile-level"' in html
    assert "Iris" not in html and 'id="tiles-title"' not in html and 'id="skills-title"' not in html
    assert "A Better Volunteer on Better Volunteer" in html
    sections.set_section(world.owner, sections.LEVEL, None)  # back to the profile's Only me
    assert html_for(world.visitor, url(profile))[0] == 404


def test_the_link_preview_names_only_what_a_visitor_sees(world, split):
    sections.set_section(world.owner, sections.NAME, CONNECTIONS)
    _status, html = html_for(world.connection, url(split))
    assert "<title>Iris on Better Volunteer" in html  # the connection sees her name
    assert 'og:title" content="A Better Volunteer on Better Volunteer"' in html
    assert "Iris" not in re.search(r'og:title" content="[^"]*', html)[0]
    _status, html = html_for(world.visitor, url(split))
    assert "Iris" not in html and 'id="tiles-title"' not in html


def test_no_visitor_no_preview(world):
    profile = share(world, CONNECTIONS)
    status, html = html_for(world.connection, url(profile))
    assert status == 200 and "og:title" not in html and "og:image" not in html


def test_the_owners_own_link_shows_what_a_visitor_sees_and_their_page_shows_everything(
    world, split
):
    _status, html = html_for(world.owner, url(split))
    assert "This is how others see your profile." in html and 'id="tiles-title"' not in html
    _status, html = html_for(world.owner, reverse("profiles:me"))
    assert 'id="tiles-title"' in html and 'id="skills-title"' in html and "share-card" in html
    share_card = html[html.index("share-card") :]
    assert "Verified volunteer hours" not in share_card  # the card shows what the link shows


def test_the_owner_is_told_who_else_opens_a_page_no_visitor_can(world):
    for audience, words in (
        (CONNECTIONS, "Only you and your connections can see this page."),
        (CHOSEN, "Only you and the connections on your chosen lists can see this page."),
        (ONLY_ME, "Only you can see this page, because your profile is private."),
    ):
        profile = share(world, audience)
        assert words in html_for(world.owner, url(profile))[1], audience
    _status, html = html_for(world.owner, reverse("profiles:me"))
    assert "Your profile is private" in html and "share-card" not in html


def test_a_minors_profile_never_opens_to_a_visitor_and_offers_no_public_choice(world, monkeypatch):
    profile = share(world, PUBLIC)  # chosen before an age band was known
    monkeypatch.setattr(minors, "is_minor", lambda user: user.pk == world.owner.pk)
    for name in ("visitor", "member", "employer", "nonprofit", "staff"):
        assert html_for(world.viewers[name], url(profile))[0] == 404, name
    assert html_for(world.connection, url(profile))[0] == 200
    with pytest.raises(ValueError):
        services.set_visibility(world.owner, PUBLIC)
    with pytest.raises(ValueError):
        sections.set_section(world.owner, sections.NAME, PUBLIC)
    _status, html = html_for(world.owner, reverse("profiles:me"))
    assert "Now: you and your connections see your profile." in html
    for page in ("profiles:edit", "profiles:privacy"):
        _status, html = html_for(world.owner, reverse(page))
        assert 'value="public"' not in html and 'value="connections"' in html, page


def test_a_profile_our_team_hid_opens_to_its_owner_alone(world):
    profile = share(world, CONNECTIONS)
    HideLine.objects.create(
        kind="profile", profile=profile, from_hidden=False, to_hidden=True, reason="spam"
    )
    for name in VIEWERS:
        expected = 200 if name == "owner" else 404
        assert html_for(world.viewers[name], url(profile))[0] == expected, name
    assert sections.many(world.connection, [world.owner.pk]) == {}


def test_a_closed_account_opens_to_nobody(world):
    profile = share(world, PUBLIC)
    world.owner.is_active = False
    world.owner.save(update_fields=["is_active"])
    assert html_for(world.listed, url(profile))[0] == 404
    assert html_for(world.visitor, url(profile))[0] == 404
