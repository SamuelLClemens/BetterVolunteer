"""The switch file of the giving pledges (BZ4): it ships OFF, with the limits as plain numbers."""

from apps.giving import config


def test_the_feature_ships_off_with_sane_limits():
    settings = config.settings()
    assert settings.pledges_enabled is False
    assert 0 < settings.max_open_pledges and 0 < settings.max_units
