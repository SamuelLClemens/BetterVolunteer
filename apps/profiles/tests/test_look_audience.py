"""Profile layout under the one rule (PV1c), for each audience and each of the eight viewers: a hidden part is gone from the page, from lists of people and from what a nonprofit sees, while its owner sees it marked; the pinned badge, the guide avatar and the accent follow the sections they belong to; a minor's highlight never reaches a visitor, an employer or a nonprofit."""

import pytest
from django.test import Client
from django.urls import reverse

from apps.audience.models import AUDIENCES, CONNECTIONS, ONLY_ME, PUBLIC
from apps.audience.tests.conftest import SEES, VIEWERS
from apps.mascot import kit
from apps.profiles import look, sections, services
from apps.profiles.models import MemberSkill
from apps.quests import minors
from apps.volunteers import stats

from .conftest import give_hours, share

PINNED = 'id="pin-title"'
SKILLS = 'id="skills-title"'
NOTE = "Skills: hidden. Only you see this part."


def html_for(viewer, address):
    client = Client()
    if viewer.is_authenticated:
        client.force_login(viewer)
    response = client.get(address)
    return response.status_code, response.content.decode()


def url(profile):
    return reverse("profiles:detail", kwargs={"handle": profile.handle})


@pytest.fixture
def laid_out(world, org, monkeypatch):
    """Iris has hours, a declared skill and the Connector badge (one friend joined); she chose plum, the waving guide, pinned Connector and hid her Skills."""
    monkeypatch.setattr(services.invite, "people_joined", lambda user: 1)
    give_hours(world.owner, org, 10)
    MemberSkill.objects.create(user=world.owner, skill="teamwork")
    owner = world.owner
    look.set_accent(owner, "plum")
    look.set_avatar(owner, "wave")
    view = services.build(services.profile_for(owner), sections.ALL)
    look.set_pin(owner, "badge", "connector", view)
    look.set_hidden(owner, "skills", True)
    return world


@pytest.mark.parametrize("viewer", VIEWERS)
@pytest.mark.parametrize("audience", [code for code, _label in AUDIENCES])
def test_each_viewer_sees_the_layout_only_where_the_rule_lets_them(laid_out, viewer, audience):
    profile = share(laid_out, audience)
    look.set_hidden(
        laid_out.owner, "skills", True
    )  # share() rewrites the sections, never the layout
    status, html = html_for(laid_out.viewers[viewer], url(profile))
    assert status == (200 if audience in SEES[viewer] else 404)
    if status != 200:
        return
    owner = (
        viewer == "owner" and audience not in SEES["visitor"]
    )  # a page a visitor may open shows its owner the visitor's view
    assert (SKILLS in html, NOTE in html) == (owner, owner)
    assert PINNED in html and "Connector" in html
    assert 'data-accent="plum"' in html
    assert ('class="mascot ' in html) == bool(kit.pose("wave"))


@pytest.mark.parametrize("viewer", [v for v in VIEWERS if v != "owner"])
def test_a_hidden_part_is_hidden_from_every_other_viewer_by_the_rule_itself(laid_out, viewer):
    profile = share(laid_out, PUBLIC)
    look.set_hidden(laid_out.owner, "skills", True)
    assert sections.SKILLS not in sections.visible(laid_out.viewers[viewer], profile)
    assert sections.SKILLS in sections.visible(laid_out.owner, profile)
    found = sections.items(profile)
    assert sections.reach({sections.SKILLS: found[sections.SKILLS]}) == ONLY_ME


def test_a_hidden_part_leaves_lists_of_people_and_the_nonprofit_view(laid_out):
    share(laid_out, CONNECTIONS)
    owner = laid_out.owner
    look.set_hidden(owner, "skills", True)
    (_handle, keys) = sections.many(laid_out.connection, [owner.pk])[owner.pk]
    assert sections.SKILLS not in keys and sections.NAME in keys
    sections.set_section(owner, sections.SKILLS, CONNECTIONS)
    from apps.audience.tests.conftest import connect  # noqa: PLC0415

    connect(owner, laid_out.nonprofit)
    assert stats.declared_skills([owner.pk], laid_out.nonprofit) == {}
    look.set_hidden(owner, "skills", False)  # shown again: the audience it had comes back
    assert stats.declared_skills([owner.pk], laid_out.nonprofit) == {owner.pk: ["teamwork"]}


def test_hiding_the_badges_takes_the_pinned_badge_with_them(laid_out):
    profile = share(laid_out, PUBLIC)
    look.set_hidden(laid_out.owner, "badges", True)
    for name in VIEWERS:  # the owner's own link shows a public page as a visitor sees it
        status, html = html_for(laid_out.viewers[name], url(profile))
        assert status == 200 and PINNED not in html and 'id="badges-title"' not in html, name
    _status, html = html_for(laid_out.owner, reverse("profiles:me"))
    assert PINNED in html and "Badges: hidden. Only you see this part." in html


def test_the_guide_avatar_follows_the_photo_section(laid_out):
    profile = share(laid_out, PUBLIC)
    sections.set_section(laid_out.owner, sections.PHOTO, CONNECTIONS)
    assert look.avatar_of(profile, sections.visible(laid_out.member, profile)) == ""
    seen = sections.visible(laid_out.connection, profile)
    assert look.avatar_of(profile, seen) == ("wave" if kit.pose("wave") else "")


def test_the_page_never_lists_a_profile_in_the_sitemap(laid_out, client):
    profile = share(laid_out, PUBLIC)
    assert profile.handle not in client.get("/sitemap.xml").content.decode()


def test_a_minors_pinned_badge_never_reaches_a_visitor_an_employer_or_a_nonprofit(
    laid_out, monkeypatch
):
    profile = share(laid_out, PUBLIC)  # chosen before an age band was known
    monkeypatch.setattr(minors, "is_minor", lambda user: user.pk == laid_out.owner.pk)
    for name in ("visitor", "member", "employer", "nonprofit", "staff"):
        status, html = html_for(laid_out.viewers[name], url(profile))
        assert status == 404 and PINNED not in html, name
    for name in ("connection", "listed", "owner"):
        status, html = html_for(laid_out.viewers[name], url(profile))
        assert status == 200 and PINNED in html, name
    assert (SKILLS in html_for(laid_out.connection, url(profile))[1]) is False
