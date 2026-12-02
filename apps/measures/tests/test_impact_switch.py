"""The Donate switch of the Impact page as shipped (DN1): data/impact.json has it OFF, and a file that is missing, broken or holds only the switch means OFF."""

from apps.measures import impact_config


def test_the_shipped_file_has_the_switch_off_and_a_file_that_cannot_be_read_means_off(
    monkeypatch, tmp_path
):
    impact_config.settings.cache_clear()
    shipped = impact_config.settings()
    assert shipped.donate_enabled is False and not hasattr(shipped, "hourly_value")
    for text in (None, "{not json", '{"donate_enabled": true}'):
        broken = tmp_path / "impact.json"
        if text is not None:
            broken.write_text(text)
        monkeypatch.setattr(impact_config, "SOURCE", broken)
        impact_config.settings.cache_clear()
        assert impact_config.settings().donate_enabled is False
        assert impact_config.donate_open() is False
    impact_config.settings.cache_clear()
