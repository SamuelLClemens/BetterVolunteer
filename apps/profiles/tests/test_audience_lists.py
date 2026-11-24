"""The one rule beyond the profile page (PV1): today's private or public choice is every section's audience (read, never rewritten), the photo and banner follow their sections on the page and on the image route, People you may have met links only to a profile the viewer may open, a nonprofit sees declared skills only where the Skills section lets it, and lists of people cost a fixed number of queries."""

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client
from django.urls import reverse

from apps.audience.models import CHOSEN, CONNECTIONS, ONLY_ME, PUBLIC
from apps.audience.tests.conftest import connect
from apps.media.tests import images
from apps.profiles import pictures, sections, services
from apps.profiles.models import MemberSkill, Profile
from apps.social import meet
from apps.social.tests.conftest import opt_in, past_day, worked
from apps.volunteers import stats

from .conftest import share


def put(user, kind):
    upload = SimpleUploadedFile("p.png", images.png((600, 400)), "image/png")
    return pictures.set_picture(user, kind, upload, {})


def fetch(viewer, image):
    client = Client()
    if viewer.is_authenticated:
        client.force_login(viewer)
    return client.get(f"/images/{image.key}/").status_code


def audiences(profile):
    return {item.audience for item in sections.items(profile).values()}


def test_todays_private_or_public_choice_is_every_sections_audience(world):
    profile = services.profile_for(world.owner)
    assert profile.visibility == "private" and audiences(profile) == {ONLY_ME}
    services.set_visibility(world.owner, "public")
    profile.refresh_from_db()
    assert audiences(profile) == {PUBLIC}
    assert sections.visible(world.visitor, profile) == sections.ALL
    Profile.objects.filter(pk=profile.pk).update(visibility="mystery")  # a value nobody knows
    profile.refresh_from_db()
    assert audiences(profile) == {ONLY_ME} and sections.visible(world.listed, profile) == set()


def test_the_photo_and_banner_follow_their_own_sections(world):
    profile = services.set_visibility(world.owner, "public")
    photo, banner = put(world.owner, "photo"), put(world.owner, "banner")
    sections.set_section(world.owner, sections.BANNER, CONNECTIONS)
    profile = Profile.objects.select_related("photo", "banner", "user").get(pk=profile.pk)
    for name, sees_banner in (("visitor", False), ("member", False), ("connection", True)):
        viewer = world.viewers[name]
        shown = pictures.shown(profile, viewer)
        assert (shown.photo, shown.banner) == (photo, banner if sees_banner else None), name
        expected = (200, 200 if sees_banner else 404)
        assert (fetch(viewer, photo), fetch(viewer, banner)) == expected, name
    assert pictures.public_photo(profile) == photo
    sections.set_section(world.owner, sections.PHOTO, ONLY_ME)
    assert pictures.public_photo(profile) is None and fetch(world.listed, photo) == 404
    assert fetch(world.owner, photo) == 200


@pytest.fixture
def met(world, org):
    """Iris met Cody (her connection) and Mona (not a connection) on one verified day; all opted in."""
    day = past_day(org)
    for person in (world.owner, world.connection, world.member):
        worked(person, day)
    opt_in(world.owner, world.connection, world.member)
    return services.profile_for(world.owner)


def test_people_you_may_have_met_link_only_to_a_profile_the_viewer_may_open(world, met):
    share(world, CONNECTIONS)
    (card,) = meet.cards([world.owner.pk], world.connection)
    assert card.profile_handle == met.handle
    (card,) = meet.cards([world.owner.pk], world.member)
    assert card.profile_handle == ""
    (card,) = meet.cards([world.owner.pk])  # no viewer reads as a visitor
    assert card.profile_handle == ""
    client = Client()
    client.force_login(world.connection)
    html = client.get(reverse("social:people")).content.decode()
    assert reverse("profiles:detail", kwargs={"handle": met.handle}) in html


def test_a_nonprofit_sees_declared_skills_only_where_the_skills_section_lets_it(world):
    MemberSkill.objects.create(user=world.owner, skill="teamwork")
    services.set_visibility(world.owner, "public")
    sections.set_section(world.owner, sections.SKILLS, CHOSEN, [world.family.pk])
    assert stats.declared_skills([world.owner.pk], world.nonprofit) == {}
    assert stats.declared_skills([world.owner.pk]) == {}
    assert stats.declared_skills([world.owner.pk], world.listed) == {world.owner.pk: ["teamwork"]}
    connect(world.owner, world.nonprofit)
    sections.set_section(world.owner, sections.SKILLS, CONNECTIONS)
    expected = {world.owner.pk: ["teamwork"]}
    assert stats.declared_skills([world.owner.pk], world.nonprofit) == expected


def test_a_list_of_people_costs_the_same_queries_for_three_or_twenty(
    world, django_user_model, django_assert_max_num_queries
):
    people = [world.owner, world.connection, world.listed]
    services.set_visibility(world.connection, "public")
    services.profile_for(world.listed)  # a member without a profile is left out of any list
    sections.set_section(world.owner, sections.NAME, CHOSEN, [world.family.pk])
    for n in range(17):
        person = django_user_model.objects.create_user(f"crowd{n}@example.com")
        if n % 2:
            services.set_visibility(person, "public")
        else:
            sections.set_section(person, sections.NAME, CONNECTIONS)
        connect(world.listed, person)
        people.append(person)
    with django_assert_max_num_queries(7):
        found = sections.many(world.listed, [p.pk for p in people])
    assert len(found) == 20 and found[world.owner.pk][1] == {sections.NAME}
    assert found[world.listed.pk][1] == sections.ALL  # her own
    assert sections.many(world.member, [p.pk for p in people[:3]]) == {
        world.connection.pk: (services.profile_for(world.connection).handle, sections.ALL)
    }
