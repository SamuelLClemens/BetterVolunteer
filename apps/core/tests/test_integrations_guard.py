"""Tests for the integrations guard (scripts/check_integrations.py): a missing flag, a wrong state and a missing connection are flagged, and the real inventory passes."""

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HEAD = "| Connection | State | Flag | Needs | Owner step |\n| --- | --- | --- | --- | --- |\n"
WORDS = "email image bucket google wallet payments goatcounter nps public-data credential share structured data"


def reader(files):
    def read(rel):
        if rel not in files:
            raise FileNotFoundError(rel)
        return files[rel]

    return read


def guard():
    spec = importlib.util.spec_from_file_location(
        "check_integrations", ROOT / "scripts/check_integrations.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run(rows, data=None, code="", flows=""):
    files = {
        "docs/INTEGRATIONS.md": HEAD + rows + "\n" + WORDS,
        "data/a.json": json.dumps(data or {"on": True, "off": False, "n": {"k": False}}),
        "apps/x.py": code,
        ".github/workflows/deploy.yml": flows,
    }
    return guard().check_integrations(list(files), reader(files))


def row(state, flag):
    return f"| Thing | {state} | {flag} | needs | step |\n"


def test_a_correct_inventory_passes():
    assert not run(row("ON", "`data/a.json:on`") + row("OFF", "`data/a.json:n.k`"))


def test_a_flag_missing_from_the_data_file_is_flagged():
    assert any("no key" in e for e in run(row("OFF", "`data/a.json:gone`")))
    assert any("missing" in e for e in run(row("OFF", "`data/none.json:x`")))


def test_a_state_that_disagrees_with_the_data_file_is_flagged():
    assert any("otherwise" in e for e in run(row("ON", "`data/a.json:off`")))
    assert any("otherwise" in e for e in run(row("OFF", "`data/a.json:on`")))


def test_environment_names_and_variables_must_exist_in_code_or_workflows():
    assert run(row("ENV", "`env:BV_NOPE`"), code="x") and run(row("ENV", "`var:NOPE`"), flows="x")
    assert not run(row("ENV", "`env:BV_OK` `var:OK`"), code="BV_OK", flows="OK")


def test_a_row_with_no_flag_and_a_missing_connection_word_are_flagged():
    assert any("no flag" in e for e in run(row("OFF", "nothing")))
    files = {"docs/INTEGRATIONS.md": HEAD + row("ENV", "`env:A`")}
    assert any(
        "never mentions" in e for e in guard().check_integrations(list(files), reader(files))
    )


def test_the_real_inventory_passes():
    project_map = importlib.util.spec_from_file_location("map", ROOT / "scripts/map.py")
    module = importlib.util.module_from_spec(project_map)
    project_map.loader.exec_module(module)
    files = module.project_files()
    errors = guard().check_integrations(files, lambda rel: (ROOT / rel).read_text(encoding="utf-8"))
    assert errors == []
