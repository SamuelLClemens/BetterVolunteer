"""Record links (G11): the address is stored only as a hash, the expiry is the member's within bounds, a link can be revoked, and an unknown, expired, revoked, withdrawn or minor's link and a link with the switch off all resolve to nothing."""

from datetime import timedelta

import pytest
from django.utils import timezone

from apps.professional import links, parts
from apps.professional.models import RecordLink
from apps.quests import minors


def make(user, wanted=(parts.HOURS,), days=30, **fields):
    return links.create(user, list(wanted), days, **fields)


def test_only_a_hash_of_the_address_is_stored(volunteer, switches):
    switches(record_link_enabled=True)
    link, token = make(volunteer)
    assert link.token_hash != token and token not in link.token_hash
    assert len(link.token_hash) == 64 and len(token) >= 30
    row = RecordLink.objects.values().get(pk=link.pk)
    assert token not in " ".join(str(value) for value in row.values())
    assert links.resolve(token).pk == link.pk


def test_nothing_is_made_while_the_switch_is_off(volunteer, switches):
    with pytest.raises(links.Refused):
        make(volunteer)
    assert not RecordLink.objects.exists()


def test_expiry_bounds(volunteer, switches):
    switches(record_link_enabled=True, link_max_days=90)
    for bad in (0, -1, 91, "30", None, True):
        with pytest.raises(links.Refused):
            make(volunteer, days=bad)
    link, _token = make(volunteer, days=90)
    assert timedelta(days=89) < link.expires_at - timezone.now() <= timedelta(days=90)
    link, _token = make(volunteer, days=1)
    assert link.expires_at - timezone.now() <= timedelta(days=1)


def test_a_link_needs_a_part_that_may_show(volunteer, switches):
    switches(record_link_enabled=True)
    for wanted in ((), ("nonsense",), (parts.RECOMMENDATIONS,)):  # held: switch off
        with pytest.raises(links.Refused):
            make(volunteer, wanted)
    link, _token = make(volunteer, (parts.HOURS, parts.RECOMMENDATIONS, "nonsense"))
    assert link.parts == [parts.HOURS]


def test_a_member_has_a_limited_number_of_live_links(volunteer, switches):
    switches(record_link_enabled=True, links_per_member=2)
    first, _a = make(volunteer)
    make(volunteer)
    with pytest.raises(links.Refused):
        make(volunteer)
    links.revoke(volunteer, first.pk)  # a revoked link frees a place
    make(volunteer)


def test_an_expired_link_resolves_to_nothing(volunteer, switches):
    switches(record_link_enabled=True)
    link, token = make(volunteer)
    assert links.resolve(token, now=link.expires_at - timedelta(seconds=1))
    assert links.resolve(token, now=link.expires_at) is None
    assert links.resolve(token, now=link.expires_at + timedelta(days=1)) is None


def test_a_revoked_link_resolves_to_nothing_and_only_its_owner_can_revoke_it(
    volunteer, walt, switches
):
    switches(record_link_enabled=True)
    link, token = make(volunteer)
    assert links.revoke(walt, link.pk) is False and links.resolve(token)
    assert links.revoke(volunteer, link.pk) is True and links.resolve(token) is None
    assert links.revoke(volunteer, link.pk) is False


@pytest.mark.parametrize("token", ["", "x", "not-a-token", "A" * 40])
def test_an_unknown_token_resolves_to_nothing(switches, db, token):
    switches(record_link_enabled=True)
    assert links.resolve(token) is None


def test_the_switch_off_closes_every_link(volunteer, switches):
    switches(record_link_enabled=True)
    _link, token = make(volunteer)
    switches(record_link_enabled=False)
    assert links.resolve(token) is None


def test_a_hidden_profile_a_closed_account_or_a_minor_closes_the_link(
    volunteer, switches, staff_user, monkeypatch
):
    from apps.profiles import services  # noqa: PLC0415
    from apps.safety import hide  # noqa: PLC0415

    switches(record_link_enabled=True)
    _link, token = make(volunteer)
    monkeypatch.setattr(minors, "is_minor", lambda user: True)
    assert links.resolve(token) is None
    monkeypatch.undo()
    switches(record_link_enabled=True)
    assert links.resolve(token)
    hide.set_hidden(services.profile_for(volunteer), True, "offensive", staff_user)
    assert links.resolve(token) is None
    hide.set_hidden(services.profile_for(volunteer), False, "mistake", staff_user)
    volunteer.is_active = False
    volunteer.save(update_fields=["is_active"])
    assert links.resolve(token) is None


def test_a_minor_cannot_make_a_link(volunteer, switches, monkeypatch):
    switches(record_link_enabled=True)
    monkeypatch.setattr(minors, "is_minor", lambda user: True)
    with pytest.raises(links.Refused):
        make(volunteer)


def test_the_note_is_trimmed(volunteer, switches):
    switches(record_link_enabled=True)
    link, _token = make(volunteer, note="  " + "x" * 80)
    assert link.note == "x" * links.NOTE_MAX
