"""Translation guard used by check.py: every feature has a catalogue per language; untranslated strings fail only with --release."""

LANGS = ("he", "ar", "ru", "es", "fr", "pt_BR", "de", "zh_Hans", "hi")


def parse_po(text):
    """(msgid, msgstr, fuzzy) for each entry; the header and obsolete entries are skipped."""
    entries, current, field, fuzzy = [], {}, None, False
    for line in text.splitlines() + [""]:
        line = line.strip()
        if not line:
            if current.get("msgid"):
                entries.append((current["msgid"], current.get("msgstr", ""), fuzzy))
            current, field, fuzzy = {}, None, False
        elif line.startswith("#,") and "fuzzy" in line:
            fuzzy = True
        elif line.startswith("#"):
            continue
        elif line.startswith(("msgid ", "msgstr ")):
            field, value = line.split(" ", 1)
            current[field] = value.strip('"')
        elif line.startswith('"') and field:
            current[field] += line.strip('"')
    return entries


def check_i18n(files, read, release):
    """Return (errors, note): missing catalogues are errors; untranslated counts become errors with --release."""
    catalogs = [rel for rel in files if rel.endswith("/LC_MESSAGES/django.po")]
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
    if not catalogs:
        return errors, "untranslated: no catalogues yet"
    return errors, "untranslated: " + ", ".join(
        "%s %d" % (lang, pending.get(lang, 0)) for lang in LANGS
    )
