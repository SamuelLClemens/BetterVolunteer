"""Tests for plural forms in scripts/i18n.py and scripts/check_i18n.py (slice L5b): extraction, forms per language, fill checks, compile, and the guard's reading of plural entries."""

import gettext
import importlib.util
import json
import re
from datetime import date
from pathlib import Path

import polib
import pytest
from django.template import Context, Template
from django.utils import translation

ROOT = Path(__file__).resolve().parents[3]


def script(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


i18n = script("i18n")
check = script("check_i18n")
PAGE = (
    '{% translate "Hello" %}\n'
    "{% blocktranslate trimmed count counter=n %}{{ counter }} claim{% plural %}{{ counter }} claims"
    "{% endblocktranslate %}\n"
    "{% blocktranslate trimmed with name=x %}Hi {{ name }}, 100% sure{% endblocktranslate %}\n"
)
VIEWS = 'ngettext(\n    "%(count)d day",\n    "%(count)d days",\n    n,\n)\n'
CLAIM = ["one claim", "two claims", "%(counter)s claims"]


@pytest.fixture
def project(tmp_path, monkeypatch):
    """A one-feature copy of the project (a template with a plural block, a view with ngettext) that the script reads and writes."""
    (tmp_path / "apps/shop/templates/shop").mkdir(parents=True)
    (tmp_path / "apps/shop/templates/shop/page.html").write_text(PAGE, encoding="utf-8")
    (tmp_path / "apps/shop/views.py").write_text(VIEWS, encoding="utf-8")
    monkeypatch.setattr(i18n, "ROOT", tmp_path)
    monkeypatch.setattr(i18n, "APPS", tmp_path / "apps")
    i18n.extract(["shop"])
    return tmp_path


def catalogue(project, lang):
    return polib.pofile(str(project / f"apps/shop/locale/{lang}/LC_MESSAGES/django.po"))


def fill_file(project, pairs, lang="he"):
    path = project / "fill.json"
    path.write_text(json.dumps({"shop": {lang: pairs}}), encoding="utf-8")
    return path


def test_plural_blocks_and_ngettext_are_found_as_pairs():
    found = i18n.strings_in("rewards")
    assert found["Up to %(counter)s claim a month"][1] == "Up to %(counter)s claims a month"
    assert not [msgid for msgid in found if "{% plural" in msgid]
    assert i18n.strings_in("events")["%(date)s, %(count)d volunteer day"][1].endswith("days")


def test_block_text_becomes_the_msgid_django_looks_up(project):
    found = i18n.strings_in("shop")
    assert found["%(counter)s claim"] == (
        "apps/shop/templates/shop/page.html",
        "%(counter)s claims",
    )
    assert found["%(count)d day"] == ("apps/shop/views.py", "%(count)d days")
    assert found["Hello"][1] is None
    assert "Hi %(name)s, 100%% sure" in found  # a literal % is doubled, as Django does


@pytest.mark.parametrize(
    ("lang", "forms"), [("he", 3), ("ar", 6), ("ru", 3), ("es", 2), ("zh_Hans", 1)]
)
def test_each_language_gets_its_own_number_of_plural_forms(project, lang, forms):
    po = catalogue(project, lang)
    assert sorted(po.find("%(counter)s claim").msgstr_plural) == list(range(forms))
    assert po.metadata["Plural-Forms"] == i18n.PLURALS[lang]
    assert not po.find("Hello").msgid_plural


def test_a_plural_entry_is_open_until_every_form_has_text(project):
    po = catalogue(project, "he")
    entry = po.find("%(counter)s claim")
    assert entry in i18n.forms.pending(po)
    i18n.fill(fill_file(project, {"%(counter)s claim": CLAIM}))
    po = catalogue(project, "he")
    assert po.find("%(counter)s claim") not in i18n.forms.pending(po)
    assert po.find("%(counter)s claim").msgstr_plural[1] == "two claims"
    po.find("%(counter)s claim").msgstr_plural[2] = ""
    assert po.find("%(counter)s claim") in i18n.forms.pending(po)


def test_a_changed_plural_text_marks_the_translation_fuzzy(project):
    i18n.fill(fill_file(project, {"%(counter)s claim": CLAIM}))
    page = project / "apps/shop/templates/shop/page.html"
    page.write_text(
        PAGE.replace("{{ counter }} claims", "{{ counter }} claim(s)"), encoding="utf-8"
    )
    i18n.extract(["shop"])
    entry = catalogue(project, "he").find("%(counter)s claim")
    assert entry.msgid_plural == "%(counter)s claim(s)" and entry.fuzzy
    assert entry.msgstr_plural[0] == "one claim"  # the text is kept for the translator to correct
    i18n.fill(fill_file(project, {"%(counter)s claim": CLAIM}))
    assert not catalogue(project, "he").find("%(counter)s claim").fuzzy


def test_todo_tells_the_translator_which_counts_use_each_form(project, capsys):
    i18n.todo("he", "shop")
    lines = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    plural = next(line for line in lines if line["msgid"] == "%(counter)s claim")
    assert plural["forms"] == 3 and plural["msgid_plural"] == "%(counter)s claims"
    assert plural["examples"] == {"0": [1], "1": [2], "2": [0, 3, 4, 5]}
    assert plural["source"].endswith("page.html")
    assert "forms" not in next(line for line in lines if line["msgid"] == "Hello")
    assert i18n.forms.examples(i18n.PLURALS["ru"])[0][:3] == [1, 21, 31]
    arabic = i18n.forms.examples(i18n.PLURALS["ar"])
    assert [arabic[form][0] for form in range(6)] == [0, 1, 2, 3, 11, 100]


@pytest.mark.parametrize(
    ("text", "why"),
    [
        (["a", "b"], "list of 3"),
        ("one text", "list of 3"),
        (["a", "", "c"], "empty"),
        (["a", "b", "%(other)s"], "which the English lacks"),
        (["a", "b", "50% of %(counter)s"], "stray %"),
    ],
)
def test_fill_refuses_a_plural_translation_that_does_not_fit(project, capsys, text, why):
    code = i18n.fill(fill_file(project, {"%(counter)s claim": text}))
    assert code == 1 and why in capsys.readouterr().out
    assert catalogue(project, "he").find("%(counter)s claim").msgstr_plural[0] == ""


def test_fill_accepts_a_form_that_leaves_the_count_out_and_checks_singular_strings(project, capsys):
    pairs = {"%(counter)s claim": ["one claim", "two claims", "%(counter)s claims"], "Hello": ["x"]}
    assert i18n.fill(fill_file(project, pairs)) == 1  # a list for a string without forms
    assert "needs one text" in capsys.readouterr().out
    assert catalogue(project, "he").find("%(counter)s claim").msgstr_plural[0] == "one claim"
    assert i18n.fill(fill_file(project, {"Hi %(name)s, 100%% sure": "שלום, 100%% בטוח"})) == 1
    assert "drops" in capsys.readouterr().out


def test_the_compiled_catalogue_picks_the_hebrew_form_for_each_count(project):
    i18n.fill(fill_file(project, {"%(counter)s claim": ["one", "two", "other"]}))
    i18n.compile_all(quiet=True)
    mo = project / "apps/shop/locale/he/LC_MESSAGES/django.mo"
    with mo.open("rb") as handle:
        catalog = gettext.GNUTranslations(handle)
    got = [
        catalog.ngettext("%(counter)s claim", "%(counter)s claims", n)
        for n in (1, 2, 0, 3, 11, 100)
    ]
    assert got == ["one", "two", "other", "other", "other", "other"]


def test_review_prints_each_string_with_its_translation_and_each_plural_form(project, capsys):
    i18n.fill(fill_file(project, {"%(counter)s claim": CLAIM, "Hello": "שלום"}))
    i18n.review("he", "shop")
    out = capsys.readouterr().out
    assert "=== shop ===" in out and "EN Hello\nhe שלום" in out
    assert "EN %(counter)s claim  /  %(counter)s claims" in out
    assert (
        "he form 1 (counts 2): two claims" in out
        and "he form 2 (counts 0, 3, 4, 5): %(counter)s claims" in out
    )


def test_the_guard_reads_plural_entries():
    text = (
        'msgid "a"\nmsgid_plural "as"\nmsgstr[0] "x"\nmsgstr[1] "y"\n\n'
        'msgid "b"\nmsgid_plural "bs"\nmsgstr[0] "x"\nmsgstr[1] ""\n\n'
        '#, fuzzy\nmsgid "c"\nmsgid_plural "cs"\nmsgstr[0] "x"\nmsgstr[1] "y"\n\n'
        'msgid "d"\nmsgstr "ok"\n'
    )
    got = {msgid: (bool(done), fuzzy) for msgid, done, fuzzy in check.parse_po(text)}
    assert got == {"a": (True, False), "b": (False, False), "c": (True, True), "d": (True, False)}


def test_every_catalogue_has_the_forms_its_language_declares():
    for path in sorted((ROOT / "apps").glob("*/locale/*/LC_MESSAGES/django.po")):
        lang = path.parent.parent.name
        po = polib.pofile(str(path))
        assert po.metadata["Plural-Forms"] == i18n.PLURALS[lang], path
        for entry in po:
            if entry.msgid_plural:
                assert len(entry.msgstr_plural) == i18n.forms_of(lang), (path, entry.msgid)


def test_hebrew_plural_blocks_render_a_hebrew_form_for_each_count():
    template = Template(
        "{% load i18n %}{% blocktranslate trimmed count counter=n %}Up to {{ counter }} claim a month"
        "{% plural %}Up to {{ counter }} claims a month{% endblocktranslate %}"
    )
    with translation.override("he"):
        shown = {n: template.render(Context({"n": n})) for n in (1, 2, 5, 0)}
    assert all(any("א" <= ch <= "ת" for ch in text) for text in shown.values()), shown
    assert len({shown[1], shown[2], shown[5]}) == 3  # one, two and other read differently
    assert shown[0].replace("0", "5") == shown[5]  # zero uses the "other" form


def test_hebrew_python_ngettext_reads_a_hebrew_form():
    from apps.events import monthgrid

    with translation.override("he"):
        one, two = monthgrid.label(date(2026, 11, 3), 1), monthgrid.label(date(2026, 11, 3), 2)
    assert one != two and "volunteer" not in one + two


def test_the_image_copies_every_script_that_i18n_py_loads():
    """The image runs `python scripts/i18n.py compile`; a sibling it loads but the Dockerfile leaves out fails the build (found in CI on L5b wave 1)."""
    loaded = re.findall(
        r'sibling\("(\w+)"\)', (ROOT / "scripts/i18n.py").read_text(encoding="utf-8")
    )
    copied = [
        line
        for line in (ROOT / "Dockerfile").read_text(encoding="utf-8").splitlines()
        if line.startswith("COPY scripts/")
    ]
    assert loaded and all(any(f"scripts/{name}.py" in line for line in copied) for name in loaded)
