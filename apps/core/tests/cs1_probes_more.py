"""CS1 guard probes for the models added with PS1 and EV1 (proposals and credentials); the helpers come from test_cs1_guard, read inside each probe so the two files do not import each other at load."""

from .test_cs1_world import CITY


def _guard():
    from . import test_cs1_guard  # noqa: PLC0415

    return test_cs1_guard


def p_proposal(settings, mine, other):
    """A proposal is read only by its proposer and its host team: the other country's host answers 404 and its title never reaches this country's queue (EV1)."""
    from datetime import timedelta  # noqa: PLC0415
    from unittest import mock  # noqa: PLC0415

    from django.utils import timezone  # noqa: PLC0415

    from apps.proposals import config as proposals_config  # noqa: PLC0415
    from apps.proposals.models import Proposal  # noqa: PLC0415

    start = timezone.now() + timedelta(days=5)
    for side in (mine, other):
        Proposal.objects.create(
            proposer=side.user, host=side.org, title=f"Proposal {side.name}", description="Help.",
            starts_at=start, ends_at=start + timedelta(hours=2), timezone="UTC",
            venue_name="Hall", address="1 Main Street", city=CITY[side.code],
            place_country=side.code, latitude=1, longitude=1, radius_m=100,
            host_text_version="v1", host_typed_name="Example Host", host_accepted_at=start,
        )  # fmt: skip
    with mock.patch.object(proposals_config, "enabled", lambda: True):
        client = _guard().asked(settings, mine.code, mine.user)
        assert _guard().sees(client, "proposals:queue", other.org.slug).status_code == 404
        assert f"Proposal {mine.name}" in _guard().body(
            _guard().sees(client, "proposals:queue", mine.org.slug)
        )
        assert f"Proposal {other.name}" not in _guard().body(
            _guard().sees(client, "proposals:mine")
        )


def _credentials_on():
    """The credential switches on for a probe (the data file keeps them OFF)."""
    from dataclasses import replace  # noqa: PLC0415
    from unittest import mock  # noqa: PLC0415

    from apps.credentials import config  # noqa: PLC0415

    real = config.settings()
    on = replace(real, issue_enabled=True, verify_enabled=True, recognition_enabled=True)
    return mock.patch.object(config, "settings", lambda: on)


def p_credential(settings, mine, other):
    """A credential is opened at its public address only through the country that issued it: the other country's token answers 404 on this instance (PS1)."""
    from datetime import timedelta  # noqa: PLC0415

    from django.utils import timezone  # noqa: PLC0415

    from apps.audience.models import PUBLIC  # noqa: PLC0415
    from apps.credentials.models import Credential  # noqa: PLC0415

    tokens = {}
    for side in (mine, other):
        row = Credential.objects.create(
            owner=side.user, kind="level", code="1", name=f"Level {side.name}",
            issuer_country=side.code, jwt="x", audience=PUBLIC,
            valid_until=timezone.now() + timedelta(days=30),
        )  # fmt: skip
        tokens[side.code] = row.token
    with _credentials_on():
        client = _guard().asked(settings, mine.code)
        assert client.get(f"/credentials/c/{tokens[other.code]}/").status_code == 404
        assert client.get(f"/credentials/c/{tokens[mine.code]}/").status_code == 200


def p_recognised(settings, mine, other):
    """What a member presented from the other country is read on their own Passport page only (PS1)."""
    from datetime import timedelta  # noqa: PLC0415

    from django.utils import timezone  # noqa: PLC0415

    from apps.credentials.models import Recognised  # noqa: PLC0415

    for side, foreign in ((mine, other), (other, mine)):
        Recognised.objects.create(
            owner=side.user, issuer_country=foreign.code, jti=f"cs1-{side.code}", kind="level",
            code="1", name=f"Seen {side.name}", valid_until=timezone.now() + timedelta(days=30),
        )  # fmt: skip
    with _credentials_on():
        client = _guard().asked(settings, mine.code, mine.user)
        page = _guard().body(_guard().sees(client, "credentials:index"))
    assert f"Seen {mine.name}" in page and f"Seen {other.name}" not in page
