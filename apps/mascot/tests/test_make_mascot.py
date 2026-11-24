"""The drawing script (TR2): `scripts/make_mascot.py` writes the four poses, each facing right and left, as well-formed SVG files from a source vector, so the first pictures can be redrawn (for example with another globe); the kit itself never depends on it."""

import importlib.util
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
POSES = ("cheer", "point", "think", "wave")
SVG = "http://www.w3.org/2000/svg"


def script():
    spec = importlib.util.spec_from_file_location(
        "make_mascot", ROOT / "scripts" / "make_mascot.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_script_draws_four_poses_in_both_directions(tmp_path):
    assert script().main(["--out", str(tmp_path)]) == 0
    assert sorted(p.name for p in tmp_path.iterdir()) == sorted(
        f"{pose}{suffix}.svg" for pose in POSES for suffix in ("", "-rtl")
    )
    for path in tmp_path.iterdir():
        assert ET.fromstring(path.read_text(encoding="utf-8")).tag == f"{{{SVG}}}svg"  # noqa: S314


def test_another_source_vector_gives_another_globe_with_no_code_change(tmp_path):
    """The globe on the Israeli site is an open decision: a source with another globe is all a redraw needs."""
    ET.register_namespace("", SVG)
    tree = ET.parse(ROOT / "static" / "brand" / "logo-b1-smooth.svg")  # noqa: S314
    tree.getroot().findall(f".//{{{SVG}}}path")[3].set(
        "d", "M0,0 L10,0 L10,10 Z"
    )  # the ocean of the globe
    source = tmp_path / "other-globe.svg"
    tree.write(source, encoding="utf-8")
    out = tmp_path / "poses"
    script().main(["--source", str(source), "--out", str(out)])
    assert "M0,0 L10,0 L10,10 Z" in (out / "wave.svg").read_text(encoding="utf-8")
