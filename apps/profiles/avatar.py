"""The avatar builder (AV1): five choices (skin tone, hair, face, accessories, background) stored as part names in `Profile.avatar` and drawn server-side from our own files in `data/avatar/` (CC0 parts, see its LICENSE). The manifest `data/avatar/parts.json` is the allowlist: a name that is not in it is rejected, so no string a member sends ever reaches the filesystem or the markup; the SVG comes only from our files and the manifest's own ids and colours."""

import json
from functools import cache, lru_cache
from pathlib import Path

from django.conf import settings
from django.utils.safestring import mark_safe

DIR = Path(settings.BASE_DIR) / "data" / "avatar"
KEYS = ("skin", "hair", "face", "accessories", "background")
INK = "#2c1b18"  # the line colour of every part
CLOTHING = "#3b6f8f"  # the shoulders; the same for everyone (not one of the five choices)
LAYERS = ("hair", "face", "accessories")  # drawn in this order over the base


@lru_cache(maxsize=1)
def manifest():
    return json.loads((DIR / "parts.json").read_text(encoding="utf-8"))


def options():
    """{key: [(id, label), ...]} for the five choices, in the order the form shows them."""
    data = manifest()
    found = {
        "skin": [(row["id"], row["label"]) for row in data["skin"]],
        "background": [(row["id"], row["label"]) for row in data["background"]],
    }
    for layer in LAYERS:
        found[layer] = [(row["id"], row["label"]) for row in data["parts"][layer]]
    return {key: found[key] for key in KEYS}


def _allowed():
    return {key: {name for name, _ in rows} for key, rows in options().items()}


def clean(raw):
    """The five choices from `raw` (a mapping such as request.POST), or None unless every one is a name in the manifest. Anything else (a path, a script, a name of another list) is refused as a whole; nothing partial is kept."""
    allowed = _allowed()
    try:
        picked = {key: raw.get(key) for key in KEYS}
    except AttributeError:
        return None
    for key, value in picked.items():
        if not isinstance(value, str) or value not in allowed[key]:
            return None
    return picked


def is_set(avatar):
    """True when `avatar` (the stored JSON) holds five valid choices; an empty or damaged value is no avatar."""
    return isinstance(avatar, dict) and clean(avatar) is not None


@cache
def _inner(category, part_id):
    """The shapes of one part file (the markup between the root tags), read only for a name already checked against the manifest."""
    if category == "base":
        path = DIR / "base.svg"
    else:
        path = DIR / category / f"{part_id}.svg"
    text = path.read_text(encoding="utf-8").strip()
    return text[text.index(">") + 1 : text.rindex("</svg>")]


def render(avatar):
    """The avatar as an inline SVG string (marked safe: it is built only from our files and the manifest), or "" when no valid avatar is stored."""
    picked = clean(avatar) if isinstance(avatar, dict) else None
    if picked is None:
        return ""
    data = manifest()
    skin = next(row["hex"] for row in data["skin"] if row["id"] == picked["skin"])
    parts = [_inner("base", "")]
    for layer in LAYERS:
        if picked[layer] != "none":
            parts.append(_inner(layer, picked[layer]))
    shapes = (
        "".join(parts).replace("{skin}", skin).replace("{ink}", INK).replace("{clothing}", CLOTHING)
    )
    box = data["viewBox"]
    width, height = box.split()[2:]
    return mark_safe(  # noqa: S308 (our own files and manifest ids only)
        f'<svg class="avatar-art" xmlns="http://www.w3.org/2000/svg" viewBox="{box}" aria-hidden="true" focusable="false">'
        f'<rect class="av-bg av-bg-{picked["background"]}" width="{width}" height="{height}"/>{shapes}</svg>'
    )


def labels(avatar):
    """The labels of a member's five choices, for the screen reader text and the data download."""
    picked = clean(avatar) if isinstance(avatar, dict) else None
    if picked is None:
        return {}
    shown = options()
    return {key: dict(shown[key])[picked[key]] for key in KEYS}
