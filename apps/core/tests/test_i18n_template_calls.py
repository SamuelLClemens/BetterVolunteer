"""scripts/i18n.py extracts a string written as _("...") in a template tag's arguments, such as {% include "x.html" with label=_("Kind") %}: the Find filters were never extracted before, so Hebrew pages kept their English labels."""

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def script(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_a_call_in_a_template_tag_is_extracted(tmp_path, monkeypatch):
    i18n = script("i18n")
    templates = tmp_path / "demo" / "templates"
    templates.mkdir(parents=True)
    (templates / "t.html").write_text(
        '{% include "x.html" with label=_("Kind") any=_("Any kind") %}{% translate "Plain" %}',
        encoding="utf-8",
    )
    monkeypatch.setattr(i18n, "APPS", tmp_path)
    monkeypatch.setattr(i18n, "ROOT", tmp_path)
    assert set(i18n.strings_in("demo")) == {"Kind", "Any kind", "Plain"}


def test_every_call_in_a_shipped_template_is_in_the_hebrew_catalogues():
    import glob

    import polib

    held = set()
    for path in glob.glob(str(ROOT / "apps" / "*" / "locale" / "he" / "LC_MESSAGES" / "django.po")):
        held.update(entry.msgid for entry in polib.pofile(path))
    i18n = script("i18n")
    missing = {
        msgid
        for feature in (p.name for p in (ROOT / "apps").iterdir() if p.is_dir())
        for msgid in i18n.strings_in(feature)
        if msgid not in held
    }
    assert missing == set()
