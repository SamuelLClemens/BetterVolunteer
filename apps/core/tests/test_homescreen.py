"""Home-screen tests: a saved shortcut is named and drawn the same whichever page was open, and the strict policy still holds."""

import json
import re
import struct

import pytest
from django.conf import settings
from django.contrib.staticfiles import finders

CODES = [code for code, _name in settings.LANGUAGES]
PAGES = [f"/{code}/" for code in CODES] + ["/en/login/", "/en/plans/"]
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def png(name):
    path = finders.find(f"core/img/{name}")
    assert path, f"{name} is not in the static files"
    with open(path, "rb") as handle:
        return handle.read()


def dimensions(data):
    assert data.startswith(PNG_SIGNATURE)
    width, height = struct.unpack(">II", data[16:24])
    return width, height


@pytest.mark.parametrize("url", PAGES)
def test_every_page_head_names_and_draws_the_saved_shortcut(client, url):
    html = client.get(url).content.decode()
    assert re.search(
        r'<link rel="apple-touch-icon" sizes="180x180" href="/static/core/img/apple-touch-icon[^"]*\.png">',
        html,
    )
    assert '<link rel="manifest" href="/manifest.webmanifest">' in html
    assert '<meta name="apple-mobile-web-app-title" content="Better Volunteer">' in html
    assert 'name="theme-color"' in html


def test_manifest_names_the_app_and_lists_both_icons(client):
    response = client.get("/manifest.webmanifest")
    assert response.status_code == 200
    assert response["Content-Type"] == "application/manifest+json"
    assert "max-age=86400" in response["Cache-Control"]
    data = json.loads(response.content)
    assert data["name"] == data["short_name"] == "Better Volunteer"
    assert data["display"] == "standalone"
    assert data["start_url"] == "/"
    assert data["theme_color"].startswith("#")
    plain = [icon for icon in data["icons"] if icon.get("purpose") != "maskable"]
    sizes = {icon["sizes"]: icon for icon in plain}
    assert set(sizes) == {"192x192", "512x512"}
    maskable = [icon for icon in data["icons"] if icon.get("purpose") == "maskable"]
    assert [icon["sizes"] for icon in maskable] == ["512x512"]
    for size, icon in sizes.items():
        assert re.fullmatch(
            rf"/static/core/img/icon-{size.split('x')[0]}(\.[0-9a-f]+)?\.png", icon["src"]
        )
        assert icon["type"] == "image/png"


def test_manifest_has_no_language_prefix_and_keeps_the_strict_policy(client):
    response = client.get("/manifest.webmanifest")
    assert response.status_code == 200  # not redirected to /en/manifest.webmanifest
    assert "default-src 'self'" in response["Content-Security-Policy"]
    assert "unsafe-inline" not in response["Content-Security-Policy"]


@pytest.mark.parametrize(
    ("name", "size"), [("apple-touch-icon.png", 180), ("icon-192.png", 192), ("icon-512.png", 512)]
)
def test_icons_are_square_png_files_with_an_opaque_background(name, size):
    data = png(name)
    assert dimensions(data) == (size, size)
    colour_type = data[25]
    assert colour_type == 2  # truecolour with no alpha channel: iOS would paint transparency black
    assert b"tRNS" not in data
