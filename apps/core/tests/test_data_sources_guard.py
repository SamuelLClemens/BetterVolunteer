"""Tests for the data-sources guard (scripts/check_data_sources.py, slice BVA-13): an unlabelled DRAFT file or number fails, three sources or an ESTIMATED reason pass, and the project itself is clean."""

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
LINKS = ["https://a.example.org/x", "https://www.b.example.net/y", "https://c.example.com/z"]


def guard():
    spec = importlib.util.spec_from_file_location("cds", ROOT / "scripts/check_data_sources.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run(registry_files, data):
    """Run the guard on in-memory files: `data` maps a data path to its JSON, the registry is built from `registry_files`."""
    g = guard()
    files = {"data/" + k: json.dumps(v) for k, v in data.items()}
    files[g.REGISTRY] = json.dumps({"files": registry_files})
    return g.check_data_sources(list(files), lambda rel: files[rel])


def fact(**kw):
    base = {"id": "f1", "claim": "c", "paths": ["n"], "read_on": "2026-12-10"}
    return {**base, **kw}


DRAFT = {"x.json": {"_status": "DRAFT: founder to confirm", "n": 5}}


def test_a_draft_file_without_an_entry_fails():
    assert "no entry" in run({}, DRAFT)[0]


def test_a_file_that_is_not_draft_needs_no_entry():
    assert run({}, {"x.json": {"_status": "ON", "n": 5}}) == []


def test_owner_set_needs_a_reason():
    assert run({"x.json": {"basis": "OWNER_SET"}}, DRAFT)
    assert (
        run({"x.json": {"basis": "OWNER_SET", "reason": "A limit the owner chose here."}}, DRAFT)
        == []
    )


def test_a_fact_with_two_sources_and_no_label_fails():
    entry = {"basis": "FACTS", "facts": [fact(sources=LINKS[:2])]}
    assert "fewer than 3" in run({"x.json": entry}, DRAFT)[0]


def test_three_links_on_one_site_count_as_one():
    same = ["https://a.example.org/1", "https://a.example.org/2", "https://www.a.example.org/3"]
    assert run({"x.json": {"basis": "FACTS", "facts": [fact(sources=same)]}}, DRAFT)


def test_three_sites_pass_and_an_estimated_reason_passes():
    ok = {"basis": "FACTS", "facts": [fact(sources=LINKS)]}
    assert run({"x.json": ok}, DRAFT) == []
    est = {
        "basis": "FACTS",
        "facts": [fact(estimated={"reason": "Only one source could be read."})],
    }
    assert run({"x.json": est}, DRAFT) == []
    thin = {"basis": "FACTS", "facts": [fact(estimated={"reason": "short"})]}
    assert run({"x.json": thin}, DRAFT)


def test_a_fact_must_name_a_key_that_exists():
    entry = {"basis": "FACTS", "facts": [fact(sources=LINKS, paths=["missing"])]}
    assert "not in the file" in run({"x.json": entry}, DRAFT)[0]


def test_per_entry_files_need_a_label_on_every_entry():
    doc = {"_status": "DRAFT", "entries": [{"id": "a", "sources": LINKS[:1], "estimated": False}]}
    errors = run(
        {"x.json": {"basis": "PER_ENTRY", "reason": "Each entry carries its own label."}},
        {"x.json": doc},
    )
    assert "fewer than 3" in errors[0]


def test_the_project_is_clean():
    project_map = importlib.util.spec_from_file_location("map", ROOT / "scripts/map.py")
    mapper = importlib.util.module_from_spec(project_map)
    project_map.loader.exec_module(mapper)
    read = lambda rel: (ROOT / rel).read_text(encoding="utf-8")  # noqa: E731
    assert guard().check_data_sources(mapper.project_files(), read) == []
