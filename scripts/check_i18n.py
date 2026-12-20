"""Translation guard used by check.py: every feature has a catalogue per language; untranslated strings fail only with --release, except in a language that data/languages.json marks live, which must be 100% translated and carry its review date (slice L5a, docs/LAUNCH.md D3). Also checks data/languages.json and data/markets.json agree."""

import json

LANGS = ("he", "ar", "ru", "es", "fr", "pt_BR", "de", "zh_Hans", "hi", "vi", "tl", "ko", "uk", "am")
SOURCE = "en"  # the language the strings are written in


def locale_of(code):
    """A site language code as the catalogue folder names it: pt-br is pt_BR, zh-hans is zh_Hans."""
    first, *rest = code.split("-")
    return "_".join([first, *(part.title() if len(part) == 4 else part.upper() for part in rest)])


def check_languages(read, files, pending):
    """Errors for data/languages.json and data/markets.json (with each market's data/countries/<cc>/market.json): a live language is 100% translated and reviewed; every market offers only known languages, its default first."""
    if "data/languages.json" not in files or "data/markets.json" not in files:
        return ["data/languages.json and data/markets.json are required (slice L5a)"]
    try:
        languages = json.loads(read("data/languages.json"))["languages"]
        markets = json.loads(read("data/markets.json"))
    except (ValueError, KeyError) as error:
        return ["data/languages.json or data/markets.json is not valid: %r" % (error,)]
    errors = []
    known = {SOURCE} | {code for code in languages if locale_of(code) in LANGS}
    for code, entry in sorted(languages.items()):
        if code not in known:
            errors.append("languages.json: %s has no catalogue (add it to LANGS first)" % code)
        elif entry.get("status") not in ("live", "draft"):
            errors.append("languages.json: %s status must be live or draft" % code)
        elif entry["status"] == "live" and code != SOURCE:
            left = pending.get(locale_of(code), 0)
            if left:
                errors.append(
                    "%s is live but %d strings are untranslated or fuzzy: a live language is 100%% translated (set it to draft or finish it)"
                    % (code, left)
                )
            if not entry.get("reviewed_on"):
                errors.append(
                    "languages.json: %s is live without reviewed_on, the date of its agent review"
                    % code
                )
    if languages.get(SOURCE, {}).get("status") != "live":
        errors.append("languages.json: en is the source language and must be live")
    codes = markets.get("markets", [])
    if markets.get("default") not in codes:
        errors.append("markets.json: default must be one of the markets")
    for code in codes:  # each market's own entry is its country's market.json (slice CS4)
        name = "data/countries/%s/market.json" % code.lower()
        try:
            offered = json.loads(read(name)).get("languages", []) if name in files else None
        except ValueError:
            offered = None
        if offered is None:
            errors.append("markets.json: %s needs a valid %s" % (code, name))
        elif not offered or any(lang not in languages for lang in offered):
            errors.append(
                "markets.json: %s offers a language that languages.json does not list" % code
            )
    return errors


def text_of(entry):
    """The translation of one parsed entry; for plural forms the texts joined, or empty when any form is empty (a half-translated plural is untranslated)."""
    forms = [text for key, text in entry.items() if key.startswith("msgstr[")]
    if "msgid_plural" in entry:
        return "\n".join(forms) if forms and all(forms) else ""
    return entry.get("msgstr", "")


def parse_po(text):
    """(msgid, msgstr, fuzzy) for each entry, plural entries included; the header and obsolete entries are skipped."""
    entries, current, field, fuzzy = [], {}, None, False
    for line in text.splitlines() + [""]:
        line = line.strip()
        if not line:
            if current.get("msgid"):
                entries.append((current["msgid"], text_of(current), fuzzy))
            current, field, fuzzy = {}, None, False
        elif line.startswith("#,") and "fuzzy" in line:
            fuzzy = True
        elif line.startswith("#"):
            continue
        elif line.startswith(("msgid ", "msgid_plural ", "msgstr ", "msgstr[")):
            field, value = line.split(" ", 1)
            current[field] = value.strip('"')
        elif line.startswith('"') and field:
            current[field] += line.strip('"')
    return entries


def check_i18n(files, read, release):
    """Return (errors, note): missing catalogues are errors; untranslated counts become errors with --release, and always for a live language."""
    # config/locale holds only date words (tl, am and a few more; BV-LANG4): not a feature
    catalogs = [
        rel for rel in files if rel.startswith("apps/") and rel.endswith("/LC_MESSAGES/django.po")
    ]
    features = sorted({rel.split("/")[1] for rel in catalogs})
    errors = [
        "apps/%s/locale/%s is missing; run: uv run python scripts/i18n.py extract" % (f, lang)
        for f in features
        for lang in LANGS
        if "apps/%s/locale/%s/LC_MESSAGES/django.po" % (f, lang) not in catalogs
    ]
    pending = {}
    for rel in catalogs:
        lang = rel.split("/")[3]
        entries = parse_po(read(rel))
        pending[lang] = pending.get(lang, 0) + sum(
            1 for _, text, fuzzy in entries if not text or fuzzy
        )
    if release:
        errors += [
            "%s: %d untranslated strings" % (lang, n) for lang, n in sorted(pending.items()) if n
        ]
    errors += check_languages(read, files, pending)
    if not catalogs:
        return errors, "untranslated: no catalogues yet"
    return errors, "untranslated: " + ", ".join(
        "%s %d" % (lang, pending.get(lang, 0)) for lang in LANGS
    )
