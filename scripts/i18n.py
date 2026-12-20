"""Translation catalogues per feature: extract English strings (plural forms too), list untranslated ones, apply translations, compile."""
# Usage (uv run python scripts/i18n.py ...):
#   extract [feature ...]           add new strings to every language; drop strings no longer used
#   todo [--lang he] [--feature x]  print strings still to translate (untranslated or fuzzy) as JSON lines (input for a translation sweep)
#   fill FILE.json                  apply {"feature" or "*": {"lang": {"English": "translation"}}}; exit 1 if any was rejected
#   compile                         build .mo files (tests and scripts/dev.sh run this automatically)
#   stats                           untranslated, fuzzy and done count per language
#   review --lang he [--feature x]  print every string with its translation (plural forms with the counts that use them) for a native reviewer
# A string with plural forms (a blocktranslate with count, or ngettext) is listed under its singular English text. Its todo line adds
# msgid_plural, forms (how many the language has) and examples (counts that use each form); its translation is a list with exactly
# that many texts in form order: {"English singular": ["form 0", "form 1", ...]}. fill rejects (and reports) a text that is empty or breaks a form count, placeholder or tag (i18n_forms.py).

import argparse
import importlib.util
import json
import re
import sys
from pathlib import Path

import polib

ROOT = Path(__file__).resolve().parent.parent
APPS = ROOT / "apps"
LANGS = ("he", "ar", "ru", "es", "fr", "pt_BR", "de", "zh_Hans", "hi", "vi", "tl", "ko", "uk", "am")
PLURALS = {
    "he": "nplurals=3; plural=(n==1 ? 0 : n==2 ? 1 : 2);",
    "ar": "nplurals=6; plural=(n==0 ? 0 : n==1 ? 1 : n==2 ? 2 : n%100>=3 && n%100<=10 ? 3 : n%100>=11 ? 4 : 5);",
    "ru": "nplurals=3; plural=(n%10==1 && n%100!=11 ? 0 : n%10>=2 && n%10<=4 && (n%100<10 || n%100>=20) ? 1 : 2);",
    "es": "nplurals=2; plural=(n != 1);",
    "fr": "nplurals=2; plural=(n > 1);",
    "pt_BR": "nplurals=2; plural=(n > 1);",
    "de": "nplurals=2; plural=(n != 1);",
    "zh_Hans": "nplurals=1; plural=0;",
    "hi": "nplurals=2; plural=(n != 1);",
}
PLURALS |= {
    n: PLURALS[o] for n, o in dict(vi="zh_Hans", ko="zh_Hans", tl="es", uk="ru", am="fr").items()
}
TEMPLATE_TAG = re.compile(r"""{%\s*(?:translate|trans)\s+(["'])(.+?)\1[^%]*%}""")
TEMPLATE_BLOCK = re.compile(r"{%\s*blocktranslate\b[^%]*%}(.+?){%\s*endblocktranslate\s*%}", re.S)
PLURAL_TAG = re.compile(r"{%\s*plural\s*%}")
PYTHON_CALL = re.compile(r"""\b(?:_|gettext|gettext_lazy)\(\s*(["'])(.+?)\1\s*\)""")
NGETTEXT_CALL = re.compile(
    r"""\bngettext(?:_lazy)?\(\s*(["'])(.+?)\1\s*,\s*(["'])(.+?)\3\s*,""", re.S
)
TEMPLATE_VAR = re.compile(r"{{\s*(\w+)\s*}}")
DATA_TEXT_KEYS = ("label", "name", "fruit")  # translated keys of data files


def sibling(name):
    """Load a script next to this one as a module."""
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


forms = sibling("i18n_forms")


def features():
    return sorted(
        p.name for p in APPS.iterdir() if p.is_dir() and not p.name.startswith(("_", "."))
    )


def block_msgid(body):
    """The msgid Django looks up for the text of a blocktranslate: {{ name }} becomes %(name)s, a literal % is doubled, whitespace collapses."""
    parts = TEMPLATE_VAR.split(body)  # text, name, text, name, ..., text
    text = "".join(
        "%%(%s)s" % part if i % 2 else part.replace("%", "%%") for i, part in enumerate(parts)
    )
    return " ".join(text.split())


def strings_in(feature):
    """English strings marked for translation in one feature: {msgid: (first file it appears in, plural English text or None)}."""
    found = {}
    for path in sorted((APPS / feature).rglob("*")):
        rel = str(path.relative_to(ROOT))
        if path.suffix in (".html", ".txt"):
            text = path.read_text(encoding="utf-8")
            for match in TEMPLATE_TAG.finditer(text):
                found.setdefault(match.group(2), (rel, None))
            for match in TEMPLATE_BLOCK.finditer(text):
                singular, *plural = PLURAL_TAG.split(match.group(1), maxsplit=1)
                found.setdefault(
                    block_msgid(singular), (rel, block_msgid(plural[0]) if plural else None)
                )
            for match in PYTHON_CALL.finditer(text):  # _("...") in a tag's arguments
                found.setdefault(match.group(2), (rel, None))
        elif path.suffix == ".py" and not {"tests", "migrations"} & set(path.parts):
            text = path.read_text(encoding="utf-8")
            for match in PYTHON_CALL.finditer(text):
                found.setdefault(match.group(2), (rel, None))
            for match in NGETTEXT_CALL.finditer(text):
                found.setdefault(match.group(2), (rel, match.group(4)))
    for text, rel in data_labels(feature).items():
        found.setdefault(text, (rel, None))
    return found


def data_labels(feature):
    """English texts in the feature's data files: apps/<feature>/data/*.json (its causes) and data/<feature>.json (its levels)."""
    found = {}
    paths = sorted((APPS / feature / "data").glob("*.json")) + sorted(
        (ROOT / "data").glob(f"{feature}.json")
    )
    if feature == "events":  # the skills of OP1 sit in the shared data folder but belong to events
        paths.append(ROOT / "data" / "skills.json")
    for path in paths:
        for text in labels_in(json.loads(path.read_text(encoding="utf-8"))):
            found.setdefault(text, str(path.relative_to(ROOT)))
    return found


def labels_in(node):
    if isinstance(node, dict):
        for key, value in node.items():
            if key in DATA_TEXT_KEYS and isinstance(value, str):
                yield value
            else:
                yield from labels_in(value)
    elif isinstance(node, list):
        for item in node:
            yield from labels_in(item)


def forms_of(lang):
    return forms.count(PLURALS[lang])


def po_path(feature, lang):
    return APPS / feature / "locale" / lang / "LC_MESSAGES" / "django.po"


def load(feature, lang):
    path = po_path(feature, lang)
    if path.exists():
        po = polib.pofile(str(path), wrapwidth=0)
        po.metadata["Plural-Forms"] = PLURALS[lang]
        return po
    po = polib.POFile(wrapwidth=0)
    po.metadata = {
        "Content-Type": "text/plain; charset=UTF-8",
        "Language": lang,
        "Plural-Forms": PLURALS[lang],
    }
    return po


def save(po, feature, lang):
    path = po_path(feature, lang)
    path.parent.mkdir(parents=True, exist_ok=True)
    po.save(str(path))


def extract(names):
    for feature in names or features():
        found = strings_in(feature)
        if not found and not (APPS / feature / "locale").exists():
            continue
        for lang in LANGS:
            po = load(feature, lang)
            known = {entry.msgid: entry for entry in po}
            for msgid, (source, plural) in found.items():
                if msgid in known:
                    forms.sync_plural(known[msgid], plural, forms_of(lang))
                else:
                    po.append(forms.new_entry(msgid, plural, source, forms_of(lang)))
            for entry in [e for e in po if e.msgid not in found]:
                po.remove(entry)
            save(po, feature, lang)
        print(f"{feature}: {len(found)} strings")


def todo(lang, feature):
    for name in [feature] if feature else features():
        for code in [lang] if lang else LANGS:
            if po_path(name, code).exists():
                for entry in forms.pending(load(name, code)):
                    line = {"feature": name, "lang": code, "msgid": entry.msgid}
                    if entry.occurrences:
                        line["source"] = entry.occurrences[0][0]
                    if entry.msgid_plural:
                        line["msgid_plural"] = entry.msgid_plural
                        line["forms"] = forms_of(code)
                        shown = forms.examples(PLURALS[code])
                        line["examples"] = {str(form): counts for form, counts in shown.items()}
                    print(json.dumps(line, ensure_ascii=False))


def fill(file):
    data = json.loads(Path(file).read_text(encoding="utf-8"))
    applied, rejected = 0, {}
    for feature, langs in data.items():
        for name in features() if feature == "*" else [feature]:
            for lang, pairs in langs.items():
                if not po_path(name, lang).exists():
                    continue
                po = load(name, lang)
                for entry in po:
                    if entry.msgid not in pairs:
                        continue
                    text = pairs[entry.msgid]
                    problem = forms.fault(entry, text, forms_of(lang))
                    if problem:
                        rejected[(lang, entry.msgid)] = problem
                        continue
                    if entry.msgid_plural:
                        entry.msgstr_plural = dict(enumerate(text))
                    else:
                        entry.msgstr = text
                    if "fuzzy" in entry.flags:
                        entry.flags.remove("fuzzy")
                    applied += 1
                save(po, name, lang)
    print(f"applied {applied} translations")
    for (lang, msgid), problem in rejected.items():
        print(f"rejected [{lang}] {msgid!r}: {problem}")
    return 1 if rejected else 0


def review(lang, feature):
    """Print each string and its translation by feature, for a native reviewer to read; a plural string shows each form with the counts that use it."""
    shown = forms.examples(PLURALS[lang])
    for name in [feature] if feature else features():
        if not po_path(name, lang).exists():
            continue
        print(f"=== {name} ===\n")
        for entry in (e for e in load(name, lang) if not e.obsolete):
            print(f"[{entry.occurrences[0][0] if entry.occurrences else ''}]")
            print(
                f"EN {entry.msgid}" + (f"  /  {entry.msgid_plural}" if entry.msgid_plural else "")
            )
            for form, text in sorted(entry.msgstr_plural.items()):
                print(f"{lang} form {form} (counts {', '.join(map(str, shown[form]))}): {text}")
            print(f"{lang} {entry.msgstr}\n" if not entry.msgid_plural else "")


def compile_all(quiet=False):
    built = 0
    own = (
        APPS.glob("*/locale/*/LC_MESSAGES/django.po"),
        ROOT.glob("config/locale/*/LC_MESSAGES/django.po"),
    )
    for po_file in sorted([*own[0], *own[1]]):  # config/locale: date words Django lacks (BV-LANG4)
        mo_file = po_file.with_suffix(".mo")
        if not mo_file.exists() or mo_file.stat().st_mtime < po_file.stat().st_mtime:
            polib.pofile(str(po_file)).save_as_mofile(str(mo_file))
            built += 1
    if not quiet:
        print(f"compiled {built} catalogues")


def stats():
    for lang in LANGS:
        total = fuzzy = left = 0
        for feature in features():
            if po_path(feature, lang).exists():
                entries = [e for e in load(feature, lang) if not e.obsolete]
                total += len(entries)
                fuzzy += sum(1 for e in entries if e.fuzzy)
                left += sum(1 for e in entries if not e.fuzzy and not e.translated())
        done = total - fuzzy - left
        percent = 100 * done // total if total else 100
        print(f"{lang:8} {left} untranslated, {fuzzy} fuzzy, {done} of {total} done ({percent}%)")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("extract").add_argument("features", nargs="*")
    todo_cmd = sub.add_parser("todo")
    todo_cmd.add_argument("--lang")
    todo_cmd.add_argument("--feature")
    sub.add_parser("fill").add_argument("file")
    sub.add_parser("compile")
    sub.add_parser("stats")
    review_cmd = sub.add_parser("review")
    review_cmd.add_argument("--lang", required=True)
    review_cmd.add_argument("--feature")
    args = parser.parse_args()
    if args.command == "extract":
        extract(args.features)
    elif args.command == "todo":
        todo(args.lang, args.feature)
    elif args.command == "fill":
        return fill(args.file)
    elif args.command == "review":
        review(args.lang, args.feature)
    elif args.command == "compile":
        compile_all()
    else:
        stats()
    return 0


if __name__ == "__main__":
    sys.exit(main())
