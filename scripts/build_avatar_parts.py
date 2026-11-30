"""Builds data/avatar/ (the avatar parts, parts.json and LICENSE) from the three CC0 sets, once, from a folder where their npm packages were unpacked (AV1). Usage: python3 scripts/build_avatar_parts.py <folder with peeps/, lorelei/, notionists/> . The packages are read as TEXT only (nothing in them is run); each part is cut out, its colours replaced by our placeholders and passed through `apps.profiles.avatarsvg.sanitise`. Re-run only to add parts: the shipped files are the source of truth."""

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from apps.profiles.avatarsvg import sanitise  # noqa: E402

OUT = ROOT / "data" / "avatar"
VIEW = "0 0 704 704"  # every part is drawn on one 704 x 704 canvas (Open Peeps' own)
RETRIEVED = "2026-11-30"
STYLES = {
    "peeps": {
        "title": "Open Peeps", "designer": "Pablo Stanley", "licence": "CC0 1.0",
        "source": "https://www.openpeeps.com/",
        "package": "https://www.npmjs.com/package/@dicebear/open-peeps",
        "licence_url": "https://creativecommons.org/publicdomain/zero/1.0/",
    },
    "lorelei": {
        "title": "Lorelei", "designer": "Lisa Wischofsky", "licence": "CC0 1.0",
        "source": "https://www.figma.com/community/file/1198749693280469639",
        "package": "https://www.npmjs.com/package/@dicebear/lorelei",
        "licence_url": "https://creativecommons.org/publicdomain/zero/1.0/",
    },
    "notionists": {
        "title": "Notionists Neutral", "designer": "Zoish", "licence": "CC0 1.0",
        "source": "https://heyzoish.gumroad.com/l/notionists",
        "package": "https://www.npmjs.com/package/@dicebear/notionists-neutral",
        "licence_url": "https://creativecommons.org/publicdomain/zero/1.0/",
    },
}  # fmt: skip
# Open Peeps places its layers like this (its own index.js); the other two sets are fitted onto the same head by hand
HAIR_AT = "matrix(.99789 0 0 1 156 62)"
FACE_AT = "translate(315 248)"
ACC_AT = "translate(203 303)"
NOTION_AT = "translate(333 296) scale(.5)"  # a 560 px face onto the head
LORELEI_AT = "translate(82 49) scale(.6)"  # a 980 px face onto the head

HAIR = ["afro", "bangs", "bun", "cornrows", "dreads1", "flatTop", "hijab", "long", "longCurly", "medium1",
        "mohawk", "noHair1", "short2", "shaved1", "turban", "hatBeanie"]  # fmt: skip
FACE = ["calm", "smile", "smileBig", "cute", "serious", "driven", "eyesClosed", "awe"]
ACCESSORIES = ["glasses", "glasses3", "sunglasses", "sunglasses2"]
NOTION_FACES = {  # name: (brows, eyes, nose, lips)
    "notionists-1": ("variant01", "variant01", "variant01", "variant01"),
    "notionists-2": ("variant05", "variant02", "variant05", "variant08"),
    "notionists-3": ("variant09", "variant04", "variant10", "variant15"),
}
LORELEI_FACES = {  # name: (eyebrows, eyes, nose, mouth)
    "lorelei-1": ("variant01", "variant01", "variant01", "happy01"),
    "lorelei-2": ("variant05", "variant08", "variant03", "happy06"),
    "lorelei-3": ("variant10", "variant14", "variant05", "happy12"),
}
NOTION_GLASSES = ["variant01", "variant05"]
SHADES = {"variant01": "Shades", "variant05": "Heart shades"}
LORELEI_GLASSES = ["variant01", "variant03"]
SKINS = [("tone-1", "Light", "#ffdbb4"), ("tone-2", "Fair", "#edb98a"), ("tone-3", "Medium", "#d08b5b"),
         ("tone-4", "Tan", "#ae5d29"), ("tone-5", "Deep", "#694d3d"), ("tone-6", "Golden", "#f1c27d")]  # fmt: skip
BACKGROUNDS = [
    ("sky", "Sky"),
    ("sage", "Sage"),
    ("sand", "Sand"),
    ("rose", "Rose"),
    ("lilac", "Lilac"),
    ("slate", "Slate"),
]
PLACEHOLDERS = (("skin", "{skin}"), ("clothing", "{clothing}"), ("headContrast", "{ink}"))


def words(name):
    """'longCurly' -> 'Long curly', 'short2' -> 'Short 2', 'noHair1' -> 'No hair'."""
    text = re.sub(r"(?<=[a-z])(?=[A-Z0-9])", " ", name).lower()
    text = re.sub(r" 1$", "", text)
    return text[:1].upper() + text[1:]


def components(js):
    """{name: svg text} for one dicebear component file read as plain text."""
    found = {}
    for name, body in re.findall(r"^    (\w+): \(components, colors\) => `(.*?)`,?$", js, re.M):
        body = re.sub(
            r"\$\{escape\.xml\(`\$\{colors\.(\w+)\}`\)\}",
            lambda m: "{skin}" if m.group(1) == "skin" else "{ink}",
            body,
        )
        if "${" in body:
            raise SystemExit(f"unexpected code in part {name}")
        found[name] = body
    return found


def read(folder, style, component):
    path = Path(folder) / style / "package" / "lib" / "components" / f"{component}.js"
    return components(path.read_text(encoding="utf-8"))


def write(category, name, inner):
    text = sanitise(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{VIEW}">{inner}</svg>', VIEW)
    folder = OUT / category
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{name}.svg").write_text(text + "\n", encoding="utf-8")


def licence_text(manifest):
    """The LICENSE of data/avatar/: every style with its designer, source, licence and date, then every part file under its style."""
    lines = [
        "Avatar parts of Better Volunteer (AV1)", "",
        "Every part in this folder comes from one of the three sets below. Each set is released by its designer",
        "under CC0 1.0 Universal (public domain dedication): no attribution is required; we record it anyway.",
        f"Retrieved {manifest['retrieved']} as the text of the npm packages listed (their code, MIT, was not used or run;",
        "only the design files, which are CC0, were cut out). Colours were replaced by placeholders and each part",
        "was passed through the sanitiser in apps/profiles/avatarsvg.py. Open Peeps' layer placement is reused;",
        "the Notionists and Lorelei features were fitted onto its head by hand.", "",
    ]  # fmt: skip
    for key, style in manifest["styles"].items():
        lines += [
            f"Style: {style['title']} ({key})", f"  Designer: {style['designer']}", f"  Licence:  {style['licence']}",
            f"  Licence text: {style['licence_url']}", f"  Source:   {style['source']}", f"  Package:  {style['package']}",
            f"  Retrieved: {manifest['retrieved']}", "  Parts:",
        ]  # fmt: skip
        if key == "peeps":
            lines.append("    base.svg  (the head and shoulders every avatar is drawn on)")
        for layer, rows in manifest["parts"].items():
            lines += [
                f"    {layer}/{row['id']}.svg  ({row['label']})"
                for row in rows
                if row["style"] == key
            ]
        lines.append("")
    lines += [
        "Skin tones and background names in parts.json are our own choices (plain colours), not from a set.",
        "",
    ]
    return "\n".join(lines)


def main(folder):
    peeps_index = (Path(folder) / "peeps" / "package" / "lib" / "index.js").read_text(
        encoding="utf-8"
    )
    base = re.search(
        r"body: `(<g fill-rule=.*?</g>)<g transform=\"matrix", peeps_index, re.S
    ).group(1)
    for key, value in PLACEHOLDERS:
        base = re.sub(r"\$\{escape\.xml\(`\$\{colors\." + key + r"\}`\)\}", value, base)
    if "${" in base:
        raise SystemExit("unexpected code in the Open Peeps body")
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "base.svg").write_text(
        sanitise(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{VIEW}">{base}</svg>', VIEW)
        + "\n",
        encoding="utf-8",
    )
    parts = {
        "hair": [],
        "face": [],
        "accessories": [{"id": "none", "label": "None", "style": "", "file": ""}],
    }
    head, face, acc = (read(folder, "peeps", c) for c in ("head", "face", "accessories"))
    for name in HAIR:
        write("hair", f"peeps-{name}", f'<g transform="{HAIR_AT}">{head[name]}</g>')
        parts["hair"].append({"id": f"peeps-{name}", "label": words(name), "style": "peeps"})
    for name in FACE:
        write("face", f"peeps-{name}", f'<g transform="{FACE_AT}">{face[name]}</g>')
        parts["face"].append({"id": f"peeps-{name}", "label": words(name), "style": "peeps"})
    for name in ACCESSORIES:
        write("accessories", f"peeps-{name}", f'<g transform="{ACC_AT}">{acc[name]}</g>')
        parts["accessories"].append({"id": f"peeps-{name}", "label": words(name), "style": "peeps"})
    nb, ne, nn, nl, ng = (
        read(folder, "notionists", c) for c in ("brows", "eyes", "nose", "lips", "glasses")
    )
    for fid, (b, e, n, li) in NOTION_FACES.items():
        inner = (f'<g transform="translate(136 328)">{nl[li]}</g><g transform="translate(246 125)">{nn[n]}</g>'
                 f'<g transform="translate(-45 137)">{ne[e]}</g><g transform="translate(119 114)">{nb[b]}</g>')  # fmt: skip
        write("face", fid, f'<g transform="{NOTION_AT}">{inner}</g>')
        parts["face"].append({"id": fid, "label": "Ink " + fid[-1], "style": "notionists"})
    for variant in NOTION_GLASSES:
        write(
            "accessories",
            f"notionists-{variant}",
            f'<g transform="{NOTION_AT}"><g transform="translate(-45 137)">{ng[variant]}</g></g>',
        )
        parts["accessories"].append(
            {"id": f"notionists-{variant}", "label": SHADES[variant], "style": "notionists"}
        )
    lb, le, ln, lm, lg = (
        read(folder, "lorelei", c) for c in ("eyebrows", "eyes", "nose", "mouth", "glasses")
    )
    for fid, (b, e, n, m) in LORELEI_FACES.items():
        write("face", fid, f'<g transform="{LORELEI_AT}">{lb[b]}{le[e]}{ln[n]}{lm[m]}</g>')
        parts["face"].append({"id": fid, "label": "Sketch " + fid[-1], "style": "lorelei"})
    for variant in LORELEI_GLASSES:
        write("accessories", f"lorelei-{variant}", f'<g transform="{LORELEI_AT}">{lg[variant]}</g>')
        parts["accessories"].append(
            {
                "id": f"lorelei-{variant}",
                "label": "Round glasses " + str(LORELEI_GLASSES.index(variant) + 1),
                "style": "lorelei",
            }
        )
    manifest = {
        "viewBox": VIEW, "retrieved": RETRIEVED, "styles": STYLES,
        "skin": [{"id": i, "label": label, "hex": hex_} for i, label, hex_ in SKINS],
        "background": [{"id": i, "label": label} for i, label in BACKGROUNDS],
        "parts": parts,
    }  # fmt: skip
    (OUT / "parts.json").write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8")
    (OUT / "LICENSE").write_text(licence_text(manifest), encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1])
