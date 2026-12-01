"""Screens pack B: the registry number help names only the site's own country and number."""

import pytest


@pytest.mark.parametrize("market,named,unnamed", [("US", "EIN", "amuta"), ("IL", "amuta", "EIN")])
def test_the_registry_help_names_only_the_sites_own_number(
    market, named, unnamed, us_registry, il_registry
):
    from apps.orgs.forms import RegisterForm

    form = RegisterForm(market=market)
    text = f"{form.fields['identifier'].label} {form.fields['identifier'].help_text}"
    assert named.lower() in text.lower() and unnamed.lower() not in text.lower()
    assert "United States and Israel" not in text
