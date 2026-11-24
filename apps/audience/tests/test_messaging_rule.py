"""Messaging by handle follows the one rule (PV1b; the owner's decision of 2026-11-24): a member may write to someone only while they may open that person's profile, for each audience and each signed-in viewer of section 19; anyone else gets the same NotFound as an unknown handle."""

import pytest

from apps.audience.models import AUDIENCES
from apps.audience.tests.conftest import SEES, VIEWERS
from apps.messaging import services
from apps.profiles.tests.conftest import share

SENDERS = [name for name in VIEWERS if name not in ("visitor", "owner")]


def may_write(sender, profile):
    try:
        services.recipient_for(sender, profile.handle, "US")
    except services.NotFound:
        return False
    return True


@pytest.mark.parametrize("audience", [code for code, _label in AUDIENCES])
def test_a_member_writes_only_to_a_profile_they_may_open(world, audience):
    profile = share(world, audience)
    for name in SENDERS:
        assert may_write(world.viewers[name], profile) == (audience in SEES[name]), name


def test_an_old_handle_opens_nothing_once_the_profile_is_private(world):
    profile = share(world, "public")
    assert may_write(world.member, profile)
    share(world, "only_me")
    assert not may_write(world.member, profile)
    with pytest.raises(services.NotFound):
        services.recipient_for(world.member, "nosuchhandle", "US")
