"""The profile editor (PV1b), through its pages: for each audience set with a chip, and for every part, exactly the viewers of section 19 who should see that part do, and the page opens for exactly them; every part at once; the first-run setup; a minor's part is never Public; the editor is plain forms that work without JavaScript; lists go only with Chosen connections and only the member's own."""

import pytest
from django.test import Client
from django.urls import reverse

from apps.audience.models import AUDIENCES, CHOSEN, CONNECTIONS, ONLY_ME, PUBLIC, ConnectionList
from apps.audience.tests.conftest import SEES, VIEWERS
from apps.profiles import editor, sections, services
from apps.profiles.models import ProfileSection
from apps.quests import minors

CODES = [code for code, _label in AUDIENCES]


def signed_in(user):
    client = Client()
    client.force_login(user)
    return client


def status_for(viewer, profile):
    client = signed_in(viewer) if viewer.is_authenticated else Client()
    return client.get(reverse("profiles:detail", kwargs={"handle": profile.handle})).status_code


def set_part(world, key, audience, lists=()):
    data = {"key": key, "audience": audience, "lists": list(lists), "back": "edit"}
    return signed_in(world.owner).post(reverse("profiles:part"), data)


def set_every(world, audience, lists=()):
    data = {"audience": audience, "lists": list(lists), "back": "privacy"}
    return signed_in(world.owner).post(reverse("profiles:every_part"), data, follow=True)


@pytest.mark.parametrize("key", sections.KEYS)
@pytest.mark.parametrize("audience", CODES)
def test_each_part_set_with_its_chip_reaches_exactly_its_viewers(world, audience, key):
    set_every(world, ONLY_ME)
    response = set_part(world, key, audience, [world.family.pk] if audience == CHOSEN else [])
    assert response.status_code == 302 and response["Location"].endswith(f"#part-{key}")
    profile = services.profile_for(world.owner)
    for name in VIEWERS:
        viewer, sees = world.viewers[name], audience in SEES[name]
        expected = sections.ALL if name == "owner" else ({key} if sees else frozenset())
        assert sections.visible(viewer, profile) == expected, name
        assert status_for(viewer, profile) == (200 if sees else 404), name


@pytest.mark.parametrize("audience", CODES)
def test_every_part_at_once_reaches_exactly_its_viewers(world, audience):
    set_every(world, audience, [world.family.pk] if audience == CHOSEN else [])
    profile = services.profile_for(world.owner)
    for name in VIEWERS:
        sees = audience in SEES[name]
        assert sections.visible(world.viewers[name], profile) == (
            sections.ALL if sees else frozenset()
        ), name


def test_a_minors_part_is_never_public(world, monkeypatch):
    services.set_visibility(world.owner, PUBLIC)  # chosen before an age band was known
    monkeypatch.setattr(minors, "is_minor", lambda user: user.pk == world.owner.pk)
    html = signed_in(world.owner).post(
        reverse("profiles:part"), {"key": "name", "audience": PUBLIC}, follow=True
    )
    assert "Nothing of yours can be public while you are under 18." in html.content.decode()
    assert "Nothing of yours can be public" in set_every(world, PUBLIC).content.decode()
    assert not ProfileSection.objects.filter(audience=PUBLIC).exists()
    signed_in(world.owner).post(reverse("profiles:setup"), {"choice": "keep"})
    stored = set(ProfileSection.objects.values_list("audience", flat=True))
    assert stored == {CONNECTIONS}  # Public read as Connections, and kept so
    profile = services.profile_for(world.owner)
    for name in ("visitor", "member", "employer", "nonprofit", "staff"):
        assert status_for(world.viewers[name], profile) == 404, name
    assert status_for(world.connection, profile) == 200


def test_the_suggested_setup_shares_name_photo_and_level_with_connections(world):
    client = signed_in(world.owner)
    assert "Use the suggested setup" in client.get(reverse("profiles:me")).content.decode()
    response = client.post(reverse("profiles:setup"), {"choice": "suggested", "back": "me"})
    assert response["Location"] == reverse("profiles:me")
    profile = services.profile_for(world.owner)
    shared = {sections.NAME, sections.PHOTO, sections.LEVEL}
    assert sections.visible(world.connection, profile) == shared
    assert sections.visible(world.listed, profile) == shared
    assert sections.visible(world.member, profile) == frozenset()
    assert "Use the suggested setup" not in client.get(reverse("profiles:me")).content.decode()


def test_keep_it_as_it_is_changes_nothing_anyone_sees(world):
    services.set_visibility(world.owner, PUBLIC)
    profile = services.profile_for(world.owner)
    before = {name: sections.visible(world.viewers[name], profile) for name in VIEWERS}
    signed_in(world.owner).post(reverse("profiles:setup"), {"choice": "keep"})
    assert ProfileSection.objects.filter(profile=profile).count() == len(sections.KEYS)
    assert {name: sections.visible(world.viewers[name], profile) for name in VIEWERS} == before


def test_an_unknown_setup_choice_or_part_changes_nothing(world):
    client = signed_in(world.owner)
    client.post(reverse("profiles:setup"), {"choice": "everyone"})
    client.post(reverse("profiles:part"), {"key": "email", "audience": PUBLIC})
    client.post(reverse("profiles:part"), {"key": "name", "audience": "friends"})
    assert not ProfileSection.objects.exists()


def test_the_editor_is_plain_forms_that_work_without_javascript(world):
    html = signed_in(world.owner).get(reverse("profiles:edit")).content.decode()
    action = reverse("profiles:part")
    assert html.count('<details class="aud-chip"') == len(sections.KEYS)
    assert html.count(f'method="post" action="{action}"') == len(sections.KEYS)
    for key in sections.KEYS:
        assert f'id="part-{key}"' in html and f'name="key" value="{key}"' in html
    assert "<script" not in html.replace("<script src=", "") and "style=" not in html.replace(
        "<style", ""
    )
    assert "Edit mode" in html and 'name="csrfmiddlewaretoken"' in html


def test_the_pencil_is_on_the_owners_page_only(world):
    services.set_visibility(world.owner, PUBLIC)
    profile = services.profile_for(world.owner)
    edit = reverse("profiles:edit")
    assert (
        f'class="edit-pencil" href="{edit}"'
        in signed_in(world.owner).get(reverse("profiles:me")).content.decode()
    )
    address = reverse("profiles:detail", kwargs={"handle": profile.handle})
    for name in ("visitor", "member", "connection"):
        viewer = world.viewers[name]
        client = signed_in(viewer) if viewer.is_authenticated else Client()
        assert "edit-pencil" not in client.get(address).content.decode(), name
    assert Client().get(edit).status_code == 302


def test_lists_go_only_with_chosen_connections_and_only_the_members_own(world):
    set_part(world, "stats", CONNECTIONS, [world.family.pk])  # boxes left ticked are ignored
    row = ProfileSection.objects.get(key="stats")
    assert row.audience == CONNECTIONS and not row.lists.exists()
    theirs = ConnectionList.objects.create(owner=world.member, name="Theirs")
    set_part(world, "skills", CHOSEN, [theirs.pk])
    set_part(world, "badges", CHOSEN, [])
    assert not ProfileSection.objects.filter(key__in=("skills", "badges")).exists()


def test_privacy_settings_list_every_part_and_link_connections_and_lists(world):
    response = signed_in(world.owner).get(reverse("profiles:privacy"))
    html = response.content.decode()
    assert response["X-Robots-Tag"] == "noindex, nofollow"
    for label in editor.LABELS.values():
        assert str(label) in html
    for name in ("audience:connections", "audience:lists", "profiles:every_part"):
        assert reverse(name) in html
    assert "2 connections" in html and "1 list." in html
    assert (
        reverse("profiles:privacy")
        in signed_in(world.owner).get(reverse("accounts:settings")).content.decode()
    )
