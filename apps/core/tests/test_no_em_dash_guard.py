"""Tests for the no-em-dash guard (scripts/check_dashes.py): it flags the character and its HTML spellings, leaves vendored code alone, and the project itself is clean."""

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DASH = chr(0x2014)


def guard():
    spec = importlib.util.spec_from_file_location("check_dashes", ROOT / "scripts/check_dashes.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run(files):
    return guard().check_dashes(list(files), lambda rel: files[rel])


def test_the_character_and_its_html_spellings_are_flagged_with_a_line_number():
    found = run(
        {
            "a.html": "one\ntwo " + DASH + " three",
            "b.html": "x &" + "mdash; y",
            "c.html": "&#" + "8212;",
        }
    )
    assert len(found) == 3 and found[0].startswith("a.html:2:")


def test_a_json_escape_is_flagged_only_in_data_files():
    escape = "\\" + "u2014"
    assert run({"d.json": '{"t": "a' + escape + 'b"}'})
    assert not run({"paste.py": "RANGE = '" + escape + "'"})


def test_vendored_and_binary_files_are_left_alone_and_clean_text_passes():
    assert not run({"static/vendor/lib.js": DASH, "logo.png": DASH, "ok.html": "a - b, c: d."})


def test_the_project_holds_no_em_dash():
    spec = importlib.util.spec_from_file_location("map", ROOT / "scripts/map.py")
    project_map = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(project_map)

    def read(rel):
        return (ROOT / rel).read_text(encoding="utf-8", errors="replace")

    assert guard().check_dashes(project_map.project_files(), read) == []
