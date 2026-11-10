"""Plural forms and translation checks for i18n.py: how many forms a language has, which counts use each, which catalogue entries are still open, and whether a translation fits its English."""
# `header` below is a Plural-Forms line such as "nplurals=3; plural=(n==1 ? 0 : n==2 ? 1 : 2);" (PLURALS in i18n.py).

import gettext
import re

import polib

PLACEHOLDER = re.compile(
    r"%\(\w+\)[sd]|\{\w+\}"
)  # %(name)s from blocktranslate and Python, {name} from str.format
MARKUP = re.compile(r"</?\w+[^>]*>")


def count(header):
    """How many plural forms the header declares."""
    return int(re.search(r"nplurals=(\d+)", header).group(1))


def examples(header, per_form=4):
    """The first counts that use each plural form, e.g. Hebrew: {0: [1], 1: [2], 2: [0, 3, 4, 5]}."""
    pick = gettext.c2py(re.search(r"plural=(.+?);?$", header).group(1))
    shown = {form: [] for form in range(count(header))}
    for n in range(1001):
        if len(shown[pick(n)]) < per_form:
            shown[pick(n)].append(n)
    return shown


def pending(po):
    """Entries still to translate: empty, fuzzy, or a plural entry with a form missing (polib's untranslated_entries skips those)."""
    return [entry for entry in po if not entry.obsolete and not entry.translated()]


def new_entry(msgid, plural, source, forms):
    entry = polib.POEntry(msgid=msgid, msgstr="", occurrences=[(source, "")])
    if plural:
        entry.msgid_plural = plural
        entry.msgstr_plural = {form: "" for form in range(forms)}
    return entry


def sync_plural(entry, plural, forms):
    """Give an existing entry the plural shape the source now has; a changed shape keeps its text but marks it fuzzy."""
    if entry.msgid_plural == (plural or "") and len(entry.msgstr_plural) == (
        forms if plural else 0
    ):
        return
    texts = dict(entry.msgstr_plural) or {0: entry.msgstr}
    entry.msgid_plural = plural or ""
    if plural:
        entry.msgstr, entry.msgstr_plural = "", {i: texts.get(i, "") for i in range(forms)}
    else:
        entry.msgstr, entry.msgstr_plural = texts.get(0, ""), {}
    if any(texts.values()) and "fuzzy" not in entry.flags:
        entry.flags.append("fuzzy")


def fault(entry, text, forms):
    """Why a translation cannot be applied to an entry, or None when it can."""
    if entry.msgid_plural:
        if not (
            isinstance(text, list) and len(text) == forms and all(isinstance(t, str) for t in text)
        ):
            return f"needs a list of {forms} texts, one per plural form"
        texts = text
    elif isinstance(text, str):
        texts = [text]
    else:
        return "needs one text"
    if not all(t.strip() for t in texts):
        return "has an empty text"
    wanted = set(PLACEHOLDER.findall(entry.msgid + entry.msgid_plural))
    for t in texts:
        got = set(PLACEHOLDER.findall(t))
        if got - wanted:
            return f"uses {sorted(got - wanted)} which the English lacks"
        if wanted - got and not entry.msgid_plural:
            return f"drops {sorted(wanted - got)}"
        if wanted and "%" in PLACEHOLDER.sub("", t.replace("%%", "")):
            return "has a stray % (write %% for a literal one)"
        if sorted(MARKUP.findall(t)) != sorted(MARKUP.findall(entry.msgid)):
            return "does not keep the English markup"
    return None
