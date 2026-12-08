"""The avatar sanitiser gives the same clean SVG whatever another library registered with ElementTree before it (qrcode registers the "svg" prefix when the authenticator page draws its QR code), and it still rejects every unsafe SVG after that."""

from xml.etree import ElementTree as ET

import pytest
import qrcode
from qrcode.image.svg import SvgPathImage

from apps.profiles import avatar, avatarsvg

UNSAFE = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 9 9" onload="x()"><script>alert(1)</script></svg>',
    '<svg xmlns="http://www.w3.org/2000/svg"><foreignObject><p>hi</p></foreignObject></svg>',
    '<svg xmlns="http://www.w3.org/2000/svg"><style>@import url(http://e.example/a.css)</style></svg>',
    '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink">'
    '<image xlink:href="http://e.example/a.png"/><use href="#a"/></svg>',
    '<svg xmlns="http://www.w3.org/2000/svg"><path d="M0 0" onclick="x()" fill="url(#g)" style="fill:red"/></svg>',
    '<svg xmlns="http://www.w3.org/2000/svg"><circle r="1" fill="javascript:x"/><rect x="data:x"/></svg>',
    '<svg xmlns="http://www.w3.org/2000/svg" xmlns:h="http://www.w3.org/1999/xhtml"><h:script>alert(1)</h:script></svg>',
    '<svg:svg xmlns:svg="http://www.w3.org/2000/svg" viewBox="0 0 9 9"><svg:script>alert(1)</svg:script></svg:svg>',
    '<svg xmlns="http://www.w3.org/2000/svg" xmlns:x="urn:x"><x:path d="M0 0" onmouseover="x()"/></svg>',
)  # fmt: skip
BANNED = (
    "script", "foreignObject", "style", "image", "use", "onclick", "onload", "onmouseover",
    "url(", "@import", "javascript", "data:", "e.example", "alert", "xlink", "xhtml", "urn:x", "svg:",
)  # fmt: skip


@pytest.fixture
def qr_drawn_first(monkeypatch):
    """Draw an authenticator-style QR code first, on a copy of ElementTree's prefix registry that is put back after the test."""
    monkeypatch.setattr(ET, "_namespace_map", dict(ET._namespace_map))
    qrcode.make("otpauth://totp/example", image_factory=SvgPathImage).to_string()
    # the registration that used to turn the root into <svg:svg>
    assert ET._namespace_map.get(avatarsvg.SVG_NS) == "svg"


def test_every_shipped_part_is_still_clean_after_the_qr_code(qr_drawn_first):
    parts = sorted(avatar.DIR.rglob("*.svg"))
    assert parts
    for path in parts:
        assert avatarsvg.is_clean(path.read_text(encoding="utf-8")), path


def test_the_output_does_not_depend_on_registered_prefixes(monkeypatch):
    text = '<svg xmlns="http://www.w3.org/2000/svg"><g fill="#123"><path d="M0 0L9 9"/></g></svg>'
    expected = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 9 9"><g fill="#123"><path d="M0 0L9 9" /></g></svg>'
    monkeypatch.setattr(ET, "_namespace_map", dict(ET._namespace_map))
    assert avatarsvg.sanitise(text, "0 0 9 9") == expected
    for prefix in ("svg", "x", "evil"):
        ET.register_namespace(prefix, avatarsvg.SVG_NS)
        assert avatarsvg.sanitise(text, "0 0 9 9") == expected


@pytest.mark.parametrize("ordered", [False, True], ids=["alone", "after-qr"])
def test_every_unsafe_svg_is_still_rejected(ordered, request):
    if ordered:
        request.getfixturevalue("qr_drawn_first")
    for dirty in UNSAFE:
        assert not avatarsvg.is_clean(dirty), dirty
        clean = avatarsvg.sanitise(dirty, "0 0 9 9")
        assert clean.startswith('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 9 9"'), clean
        for banned in BANNED:
            assert banned not in clean, (banned, clean)
        assert avatarsvg.is_clean(clean)
