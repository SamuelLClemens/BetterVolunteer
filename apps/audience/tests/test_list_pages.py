"""Named list pages (PV1b): only the owner reaches a list (anyone else's, or one that does not exist, is a 404 for every page and button); Save keeps exactly the connections ticked; a name is refused with a message; deleting a list narrows a part shared with it to the owner alone; a part shared with a list reaches a connection only once ticked."""

import pytest
from django.test import Client
from django.urls import reverse

from apps.audience.models import ConnectionList, ListEntry
from apps.profiles import sections
from apps.profiles import services as profiles

BUTTONS = ("audience:list_people", "audience:list_rename", "audience:list_delete")


def signed_in(user):
    client = Client()
    client.force_login(user)
    return client


def on_list(named):
    return set(ListEntry.objects.filter(connection_list=named).values_list("person_id", flat=True))


def row_of(world, person):
    from apps.audience.models import Connection  # noqa: PLC0415

    return Connection.objects.get(
        asker_id__in=(world.owner.pk, person.pk), asked_id__in=(world.owner.pk, person.pk)
    ).pk


def test_a_visitor_is_sent_to_log_in(client, world):
    response = client.get(reverse("audience:list", args=[world.family.pk]))
    assert response.status_code == 302 and response["Location"].startswith("/en/login/")


@pytest.mark.parametrize("viewer", ["member", "connection", "listed", "staff"])
def test_nobody_but_the_owner_reaches_a_list(world, viewer):
    client = signed_in(world.viewers[viewer])
    assert client.get(reverse("audience:list", args=[world.family.pk])).status_code == 404
    for name in BUTTONS:
        assert (
            client.post(reverse(name, args=[world.family.pk]), {"name": "Mine"}).status_code == 404
        )
    assert ConnectionList.objects.get(pk=world.family.pk).name == "Family"
    assert on_list(world.family) == {world.listed.pk}
    assert "Family" not in client.get(reverse("audience:lists")).content.decode()


def test_the_owner_sees_every_connection_with_a_box_ticked_when_on_the_list(world):
    html = signed_in(world.owner).get(reverse("audience:list", args=[world.family.pk]))
    html = html.content.decode()
    assert html.count('name="people"') == 2  # Cody and Lisa, never Mona
    assert f'value="{row_of(world, world.listed)}" checked' in html
    assert f'value="{row_of(world, world.connection)}" checked' not in html
    assert "<script" not in html.replace("<script src=", "") and 'method="post"' in html


def test_save_keeps_exactly_the_connections_ticked_and_ignores_anyone_else(world):
    client = signed_in(world.owner)
    stranger_row = 999999  # not a row of the owner's connections
    client.post(
        reverse("audience:list_people", args=[world.family.pk]),
        {"people": [row_of(world, world.connection), stranger_row, "x"]},
    )
    assert on_list(world.family) == {world.connection.pk}


def test_make_rename_and_refuse_a_name_used_already(world):
    client = signed_in(world.owner)
    response = client.post(reverse("audience:list_create"), {"name": "  Food   bank crew "})
    crew = ConnectionList.objects.get(owner=world.owner, name="Food bank crew")
    assert response["Location"] == reverse("audience:list", args=[crew.pk])
    html = client.post(reverse("audience:list_create"), {"name": "family"}, follow=True)
    assert "You already have a list with this name." in html.content.decode()
    html = client.post(reverse("audience:list_create"), {"name": ""}, follow=True)
    assert "Give the list a name of up to 40 characters." in html.content.decode()
    client.post(reverse("audience:list_rename", args=[crew.pk]), {"name": "Crew"})
    assert ConnectionList.objects.get(pk=crew.pk).name == "Crew"


def test_a_part_shared_with_a_list_reaches_a_connection_once_ticked(world):
    profiles.set_visibility(world.owner, "private")
    sections.set_section(world.owner, sections.SKILLS, "chosen", [world.family.pk])
    profile = profiles.profile_for(world.owner)
    assert sections.visible(world.connection, profile) == frozenset()
    signed_in(world.owner).post(
        reverse("audience:list_people", args=[world.family.pk]),
        {"people": [row_of(world, world.connection), row_of(world, world.listed)]},
    )
    assert sections.visible(world.connection, profile) == {sections.SKILLS}


def test_deleting_a_list_leaves_its_parts_to_the_owner_alone(world):
    sections.set_section(world.owner, sections.SKILLS, "chosen", [world.family.pk])
    client = signed_in(world.owner)
    html = client.post(reverse("audience:list_delete", args=[world.family.pk]), follow=True)
    assert "seen by you alone" in html.content.decode()
    profile = profiles.profile_for(world.owner)
    assert sections.SKILLS not in sections.visible(world.listed, profile)
    edit = client.get(reverse("profiles:edit")).content.decode()
    assert "Chosen connections: no list, so only you" in edit
