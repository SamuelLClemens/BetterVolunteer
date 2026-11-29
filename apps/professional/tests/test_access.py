"""Who sees which professional part (G11, on PV1): each part by its own audience for each of the eight viewers, Only me by default whatever the profile says, and the cases that open nothing: a hidden profile, a closed account, a minor's Public, a held switch."""

import pytest
from django.contrib.auth.models import AnonymousUser

from apps.audience.models import CHOSEN, CONNECTIONS, ONLY_ME, PUBLIC
from apps.audience.tests.conftest import SEES, VIEWERS
from apps.professional import access, parts
from apps.professional.models import PartAudience
from apps.quests import minors


def share(world, key, audience):
    return access.set_part(
        world.owner, key, audience, [world.family.pk] if audience == CHOSEN else []
    )


@pytest.mark.parametrize("audience", [ONLY_ME, CHOSEN, CONNECTIONS, PUBLIC])
@pytest.mark.parametrize("viewer", VIEWERS)
def test_each_part_follows_its_audience_for_each_viewer(world, switches, audience, viewer):
    switches(view_enabled=True)
    share(world, parts.HOURS, audience)
    seen = parts.HOURS in access.page_for(world.viewers[viewer], world.owner)
    assert seen == (audience in SEES[viewer])


def test_a_part_with_no_row_is_only_me_even_when_the_profile_is_public(world, switches):
    from apps.profiles import services  # noqa: PLC0415

    switches(view_enabled=True)
    services.set_visibility(world.owner, "public")
    for key in parts.available():
        assert key not in access.page_for(world.member, world.owner)
        assert key in access.page_for(world.owner, world.owner)


def test_each_part_has_an_audience_of_its_own(world, switches):
    switches(view_enabled=True)
    share(world, parts.HOURS, PUBLIC)
    share(world, parts.RECOGNITION, CONNECTIONS)
    assert access.page_for(world.member, world.owner) == {parts.HOURS}
    assert access.page_for(world.connection, world.owner) == {parts.HOURS, parts.RECOGNITION}


def test_others_read_nothing_while_the_viewing_switch_is_off_but_the_owner_still_does(
    world, switches
):
    share(world, parts.HOURS, PUBLIC)
    assert access.page_for(world.member, world.owner) == frozenset()
    assert access.page_for(AnonymousUser(), world.owner) == frozenset()
    assert parts.HOURS in access.page_for(world.owner, world.owner)


def test_recommendations_are_held_for_everyone_the_owner_too(world, switches):
    switches(view_enabled=True)
    share(world, parts.RECOMMENDATIONS, PUBLIC)
    assert parts.RECOMMENDATIONS not in access.page_for(world.member, world.owner)
    assert parts.RECOMMENDATIONS not in access.page_for(world.owner, world.owner)
    switches(view_enabled=True, recommendations_enabled=True)
    assert parts.RECOMMENDATIONS in access.page_for(world.member, world.owner)


def test_a_hidden_profile_shows_nothing_to_anyone_but_the_owner(world, switches, staff_user):
    from apps.profiles import services  # noqa: PLC0415
    from apps.safety import hide  # noqa: PLC0415

    switches(view_enabled=True)
    share(world, parts.HOURS, PUBLIC)
    hide.set_hidden(services.profile_for(world.owner), True, "offensive", staff_user)
    assert access.page_for(world.member, world.owner) == frozenset()
    assert access.page_for(world.staff, world.owner) == frozenset()  # no back door
    assert parts.HOURS in access.page_for(world.owner, world.owner)


def test_a_closed_account_shows_nothing(world, switches):
    switches(view_enabled=True)
    share(world, parts.HOURS, PUBLIC)
    world.owner.is_active = False
    world.owner.save(update_fields=["is_active"])
    assert access.page_for(world.member, world.owner) == frozenset()


def test_a_minor_cannot_choose_public_and_an_old_public_reads_as_connections(
    world, switches, monkeypatch
):
    switches(view_enabled=True)
    share(world, parts.HOURS, PUBLIC)
    monkeypatch.setattr(minors, "is_minor", lambda user: user.pk == world.owner.pk)
    assert parts.HOURS not in access.page_for(world.member, world.owner)
    assert parts.HOURS in access.page_for(world.connection, world.owner)
    with pytest.raises(ValueError):
        access.set_part(world.owner, parts.RECOGNITION, PUBLIC)


def test_set_part_refuses_what_the_member_may_not_choose_and_none_resets(world):
    with pytest.raises(ValueError):
        access.set_part(world.owner, "nonsense", PUBLIC)
    with pytest.raises(ValueError):
        access.set_part(world.owner, parts.HOURS, "everyone")
    with pytest.raises(ValueError):
        access.set_part(world.owner, parts.HOURS, CHOSEN, [])  # Chosen connections needs a list
    share(world, parts.HOURS, CHOSEN)
    assert PartAudience.objects.get(user=world.owner, key=parts.HOURS).lists.count() == 1
    access.set_part(world.owner, parts.HOURS, None)
    assert not PartAudience.objects.filter(user=world.owner).exists()


def test_chips_read_each_part_as_the_owner_set_it(world):
    from apps.audience import lists  # noqa: PLC0415

    share(world, parts.HOURS, CHOSEN)
    chips = {chip.key: chip for chip in access.chips(world.owner, lists.lists_of(world.owner))}
    assert chips[parts.HOURS].audience == CHOSEN and chips[parts.HOURS].list_names == ("Family",)
    assert chips[parts.ENDORSEMENTS].audience == ONLY_ME
    assert parts.RECOMMENDATIONS not in chips  # held
