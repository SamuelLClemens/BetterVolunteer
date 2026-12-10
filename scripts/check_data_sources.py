"""Data-sources guard used by check.py (slice BVA-13, owner rule of 2026-12-04): every data file still marked DRAFT is listed in data/data_sources.json, and every outside fact in it has 3 sources on 3 different sites or an ESTIMATED label with its reason. `--write` rebuilds docs/DATA-SOURCES.md from the registry; the guard fails when the shipped file differs."""

import json
import re
import sys
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
REGISTRY = "data/data_sources.json"
DOC = "docs/DATA-SOURCES.md"
DATA_FILE = re.compile(r"data/(?:[^/]+|countries/[a-z]{2}/[^/]+)\.json")
BASES = ("OWNER_SET", "FACTS", "PER_ENTRY")
MIN_SOURCES = 3
SECOND_LEVEL = ("co", "org", "gov", "ac", "com", "edu")
HEAD = (
    "# Data sources (slice BVA-13)\n\n"
    "Built from `data/data_sources.json` by `uv run python scripts/check_data_sources.py --write`; `scripts/check.py` fails when this file differs. "
    "Rule (owner, 2026-12-04): a fact that ships needs at least 3 independent sources that agree, with the links; with fewer it is labelled ESTIMATED with its reason. "
    "Three pages that copy one origin count as one, and the guard counts distinct sites.\n\n"
    "Every number in a data file still marked DRAFT is one of: an OWNER_SET product choice (a limit, a switch, a target, a wording: it states no outside fact, so there is nothing to source; "
    "the owner confirms it), a FACTS row below (an outside fact with its links or its ESTIMATED label), or a PER_ENTRY file (observances: each entry carries its own sources or its own estimated reason).\n"
)


def is_draft(doc):
    """A data file is DRAFT when its `_status` or its `_about` says so."""
    return isinstance(doc, dict) and (
        str(doc.get("_status", "")).startswith("DRAFT")
        or str(doc.get("_about", "")).startswith("DRAFT")
    )


def site(url):
    """The site of a link: its host without www, or the last three labels for a second-level domain such as co.il."""
    labels = (urlparse(url).hostname or "").removeprefix("www.").split(".")
    keep = 3 if len(labels) > 2 and labels[-2] in SECOND_LEVEL else 2
    return ".".join(labels[-keep:])


def resolve(node, path):
    """True when the dotted path names a key (or list index) in the document."""
    for part in path.split("."):
        if isinstance(node, dict) and part in node:
            node = node[part]
        elif isinstance(node, list) and part.isdigit() and int(part) < len(node):
            node = node[int(part)]
        else:
            return False
    return True


def label_errors(where, item, need_he=False):
    """Errors for one claim or entry: 3 links on 3 sites, or an estimated reason."""
    sources = item.get("sources") or []
    bad = [u for u in sources if not str(u).startswith("https://")]
    estimated = item.get("estimated")
    errors = [f"{where}: source is not an https link: {u}" for u in bad]
    if estimated:
        if not isinstance(estimated, dict) or len(str(estimated.get("reason", "")).strip()) < 20:
            errors.append(f"{where}: ESTIMATED needs a reason of one line")
        elif need_he and len(str(estimated.get("reason_he", "")).strip()) < 10:
            errors.append(f"{where}: ESTIMATED needs reason_he as well")
    elif len({site(u) for u in sources}) < MIN_SOURCES:
        errors.append(
            f"{where}: fewer than {MIN_SOURCES} sources on different sites and no ESTIMATED label"
        )
    return errors


def fact_errors(rel, doc, facts, seen):
    errors = []
    for fact in facts:
        name = f"{rel} fact {fact.get('id', '?')}"
        if not fact.get("id") or fact["id"] in seen:
            errors.append(f"{name}: id missing or used twice")
        seen.add(fact.get("id"))
        if not str(fact.get("claim", "")).strip():
            errors.append(f"{name}: no claim")
        paths = fact.get("paths") or []
        if not paths:
            errors.append(f"{name}: no paths (the keys it covers)")
        errors += [f"{name}: path {p} is not in the file" for p in paths if not resolve(doc, p)]
        try:
            date.fromisoformat(str(fact.get("read_on", "")))
        except ValueError:
            errors.append(f"{name}: read_on must be an ISO date")
        errors += label_errors(name, fact)
    return errors


def entry_errors(rel, doc):
    entries = doc.get("entries")
    if not isinstance(entries, list) or not entries:
        return [f"{rel}: PER_ENTRY needs an entries list"]
    need_he = "/il/" in rel
    return [
        e
        for item in entries
        for e in label_errors(f"{rel} entry {item.get('id', '?')}", item, need_he)
    ]


def check_data_sources(files, read):
    """One error per draft file without a label, per claim with fewer than 3 sources and no ESTIMATED reason, and one when the doc is stale."""
    if REGISTRY not in files:
        return [f"{REGISTRY} is missing"]
    registry = json.loads(read(REGISTRY)).get("files", {})
    errors, seen = [], set()
    drafts = {}
    for rel in files:
        if DATA_FILE.fullmatch(rel) and rel != REGISTRY:
            doc = json.loads(read(rel))
            if is_draft(doc):
                drafts[rel] = doc
    for rel, doc in drafts.items():
        entry = registry.get(rel[len("data/") :])
        if not entry:
            errors.append(f"{rel} is marked DRAFT and has no entry in {REGISTRY}")
            continue
        if entry.get("basis") not in BASES:
            errors.append(f"{rel}: basis must be one of {', '.join(BASES)}")
        elif entry["basis"] == "OWNER_SET" and len(str(entry.get("reason", "")).strip()) < 20:
            errors.append(f"{rel}: OWNER_SET needs a reason")
        elif entry["basis"] == "FACTS":
            errors += fact_errors(rel, doc, entry.get("facts") or [{"id": "none"}], seen)
        elif entry["basis"] == "PER_ENTRY":
            errors += entry_errors(rel, doc)
    for name in registry:
        if f"data/{name}" not in files:
            errors.append(f"{REGISTRY} names {name}, which does not exist")
    if not errors and DOC in files and read(DOC) != render(json.loads(read(REGISTRY))):
        errors.append(
            f"{DOC} is not what `scripts/check_data_sources.py --write` makes from the registry"
        )
    return errors


def cell(text):
    return str(text).replace("|", "/").replace("\n", " ")


def render(registry):
    """docs/DATA-SOURCES.md: the owner-set files, then one row per outside fact."""
    files = registry["files"]
    owner = [(n, e) for n, e in files.items() if e["basis"] == "OWNER_SET"]
    per_entry = [(n, e) for n, e in files.items() if e["basis"] == "PER_ENTRY"]
    lines = [
        HEAD,
        "## Outside facts\n",
        "| File | Fact | Where it shows | Sources or label |",
        "|---|---|---|---|",
    ]
    for name, entry in files.items():
        for fact in entry.get("facts", []):
            if fact.get("estimated"):
                tail = "**ESTIMATED**: " + fact["estimated"]["reason"]
                if fact.get("sources"):
                    tail += " Read: " + ", ".join(fact["sources"])
            else:
                tail = "Verified: " + ", ".join(fact["sources"])
            tail += f" (read {fact['read_on']})"
            lines.append(
                f"| `{name}` | {cell(fact['claim'])} | {cell(fact.get('shows', ''))} | {cell(tail)} |"
            )
    lines += ["", "## Per-entry files\n", "| File | Rule |", "|---|---|"]
    lines += [f"| `{n}` | {cell(e['reason'])} |" for n, e in per_entry]
    lines += [
        "",
        "## Owner-set numbers (no outside fact)\n",
        "| File | Why no source applies |",
        "|---|---|",
    ]
    lines += [f"| `{n}` | {cell(e['reason'])} |" for n, e in owner]
    return "\n".join(lines) + "\n"


def main():
    registry = json.loads((ROOT / REGISTRY).read_text(encoding="utf-8"))
    if "--write" in sys.argv:
        (ROOT / DOC).write_text(render(registry), encoding="utf-8")
        print("wrote " + DOC)
        return 0
    sys.path.insert(0, str(ROOT / "scripts"))
    import map as project_map  # noqa: PLC0415

    files = project_map.project_files()
    found = check_data_sources(files, lambda rel: (ROOT / rel).read_text(encoding="utf-8"))
    print("\n".join(found) or "data sources ok")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
