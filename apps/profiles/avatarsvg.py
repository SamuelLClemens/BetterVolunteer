"""The SVG sanitiser for the avatar parts (AV1): keeps plain shapes only. Everything else is dropped: scripts, event handlers (`on*`), foreignObject, external or `data:` links, `@import` and any `url(` that does not point inside the file. Used by `scripts/build_avatar_parts.py` when a part is added and by the tests on every shipped file, so a part that is not clean is caught before it can be drawn."""

import re
from xml.etree import ElementTree as ET

SVG_NS = "http://www.w3.org/2000/svg"
# The output never relies on ElementTree's global prefix registry: another library (qrcode, drawn by
# the authenticator page) registers "svg" for this namespace, which would turn the root into <svg:svg>.
# Tags are written plain and the root carries its xmlns as an ordinary attribute instead.

TAGS = {"svg", "g", "path", "circle", "ellipse", "rect", "line", "polyline", "polygon"}
ATTRS = {
    "viewBox", "d", "fill", "fill-rule", "clip-rule", "fill-opacity", "opacity", "transform",
    "stroke", "stroke-width", "stroke-linecap", "stroke-linejoin", "stroke-opacity", "stroke-miterlimit",
    "cx", "cy", "r", "rx", "ry", "x", "y", "width", "height", "x1", "y1", "x2", "y2", "points",
}  # fmt: skip
SAFE_VALUE = re.compile(
    r"^[A-Za-z0-9#.,;:()\s{}_+\-]*$"
)  # no quote, angle bracket, ampersand or backslash can survive
FORBIDDEN = re.compile(r"url\(|@import|javascript|data:|expression|<|>", re.IGNORECASE)


def _local(tag):
    return tag.rsplit("}", 1)[-1]


def _clean(element):
    # plain name, so the output is the same whatever prefixes are registered
    element.tag = _local(element.tag)
    kept = []
    for child in list(element):
        if _local(child.tag) not in TAGS:
            element.remove(
                child
            )  # script, foreignObject, style, image, use, a ... go with everything inside them
            continue
        _clean(child)
        kept.append(child)
    for name in list(element.attrib):
        local = _local(name)
        value = element.attrib[name]
        if (
            name != local  # anything namespaced: xlink:href, xml:space
            or local not in ATTRS
            or local.startswith("on")
            or FORBIDDEN.search(value)
            or not SAFE_VALUE.match(value)
        ):
            del element.attrib[name]
    element.text = None
    element.tail = None


def sanitise(text, view_box):
    """Return the clean SVG for `text` (a string), or raise ValueError when it is not one svg root. The root is rewritten to `<svg xmlns viewBox>` only; text nodes are dropped, so `<style>` and `<title>` content never survives."""
    try:
        root = ET.fromstring(text)  # noqa: S314  (our own build step and tests only; text from a member is never parsed)
    except ET.ParseError as error:
        raise ValueError(f"not parseable SVG: {error}") from error
    if _local(root.tag) != "svg":
        raise ValueError("the root is not <svg>")
    _clean(root)
    root.attrib.clear()
    root.set("xmlns", SVG_NS)
    root.set("viewBox", view_box)
    return ET.tostring(root, encoding="unicode")


def is_clean(text):
    """True when `text` is exactly what `sanitise` would write for it: the check the tests run on every shipped part."""
    text = text.strip()
    match = re.match(r'<svg xmlns="[^"]+" viewBox="([^"]+)"', text)
    if not match:
        return False
    try:
        return sanitise(text, match.group(1)) == text
    except ValueError:
        return False
