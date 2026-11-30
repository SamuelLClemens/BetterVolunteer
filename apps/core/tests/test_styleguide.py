"""Style guide: staff only (anonymous visitors and members get a 404), not indexed, shows every part in all four modes, paints every swatch from the stylesheet and carries no inline style or script."""

import re
from pathlib import Path

import pytest
from django.urls import reverse

from apps.core import colour, styleguide

CSS = (Path(styleguide.__file__).parent / "static" / "core" / "styleguide.css").read_text()


@pytest.fixture
def url():
    return reverse("core:styleguide")


@pytest.fixture
def staff(client, django_user_model):
    user = django_user_model.objects.create_user("staff@example.com", is_staff=True)
    client.force_login(user)
    return user


def test_the_url_is_the_one_in_the_site_map(url):
    assert url == "/en/styleguide/"


def test_anonymous_visitors_get_a_404(client, url):
    assert client.get(url).status_code == 404


def test_a_member_who_is_not_staff_gets_a_404(client, django_user_model, url):
    client.force_login(django_user_model.objects.create_user("member@example.com"))
    assert client.get(url).status_code == 404


def test_staff_see_every_mode_and_the_page_is_not_indexed(client, staff, url):
    response = client.get(url)
    html = response.content.decode()
    assert response.status_code == 200
    assert response["X-Robots-Tag"] == "noindex"
    assert "no-store" in response["Cache-Control"]
    for mode in ("light-ltr", "dark-ltr", "light-rtl", "dark-rtl"):
        assert f"sheet-{mode}" in html
    assert html.count('class="sg-panel sg-') == 4 and html.count('dir="rtl" lang="he"') >= 2


def test_the_page_has_no_inline_styles_or_scripts(client, staff, url):
    html = client.get(url).content.decode()
    assert " style=" not in html and "<script" not in html.replace("<script src=", "")


def test_every_swatch_token_is_painted_and_has_both_themes():
    light, dark = colour.theme_colours("light"), colour.theme_colours("dark")
    for _group, names in styleguide.SWATCHES.items():
        for name in names:
            assert f'[data-sw="{name}"] {{ background: var({name}); }}' in CSS
            assert name in light and name in dark


def test_the_contrast_table_has_no_failing_pair():
    assert all(ok for _theme, rows in styleguide.contrast_tables() for *_rest, ok in rows)


def test_every_sprite_icon_is_listed_and_the_names_templates_use_exist():
    names = set(styleguide.icons())
    assert len(names) >= 45
    root = Path(styleguide.__file__).resolve().parents[2]
    used = set()
    for path in (root / "apps").rglob("*.html"):
        used |= set(re.findall(r'_icon\.html" with name="([a-z0-9-]+)"', path.read_text()))
    from apps.core.nav import ACCOUNT_MENU, NAV

    used |= {item.icon for items in NAV.values() for item in items}
    used |= {item.icon for item in ACCOUNT_MENU}
    assert sorted(used - names) == []
