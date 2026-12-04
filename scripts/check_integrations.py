"""Integrations guard used by check.py (slice IN1): every flag named in docs/INTEGRATIONS.md exists, and its stated state matches the data file."""

import json
import re

DOC = "docs/INTEGRATIONS.md"
FLAG = re.compile(r"`(data/[\w.-]+\.json:[\w.]+|env:[A-Z][A-Z0-9_]+|var:[A-Z][A-Z0-9_]+)`")
STATES = ("ON", "OFF", "ENV")
REQUIRED = (  # words every inventory must cover (the owner's list of 2026-12-04)
    "email",
    "image bucket",
    "google wallet",
    "payments",
    "goatcounter",
    "nps",
    "public-data",
    "credential",
    "share",
    "structured data",
)
CODE_PREFIXES = ("config/", "apps/", "scripts/")
FLOW_PREFIX = ".github/workflows/"


def table_rows(text):
    """Rows of the connection table: (line number, cells) for each line with five cells and a state."""
    rows = []
    for number, line in enumerate(text.splitlines(), 1):
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if line.startswith("|") and len(cells) == 5 and cells[1] in STATES + ("State",):
            if cells[1] != "State":
                rows.append((number, cells))
    return rows


def json_value(spec, read, cache):
    """The value of `data/x.json:a.b` or a KeyError-style message when the file or key is absent."""
    path, _, key = spec.partition(":")
    if path not in cache:
        try:
            cache[path] = json.loads(read(path))
        except (OSError, ValueError):
            cache[path] = None
    node = cache[path]
    if node is None:
        return None, "%s is missing or not valid JSON" % path
    for part in key.split("."):
        if not isinstance(node, dict) or part not in node:
            return None, "%s has no key %s" % (path, key)
        node = node[part]
    return node, ""


def check_integrations(files, read):
    errors = []
    if DOC not in files:
        return ["%s is missing (one table of every connection)" % DOC]
    text = read(DOC)
    rows = table_rows(text)
    if not rows:
        return [
            "%s: no connection table rows found (five cells: Connection, State, Flag, Needs, Owner step)"
            % DOC
        ]
    code = "\n".join(
        read(f) for f in files if f.startswith(CODE_PREFIXES) and f.endswith((".py", ".sh"))
    )
    flows = "\n".join(read(f) for f in files if f.startswith(FLOW_PREFIX))
    cache = {}
    for number, cells in rows:
        name, state, flags = cells[0], cells[1], FLAG.findall(cells[2])
        where = "%s:%d (%s)" % (DOC, number, name)
        if not flags:
            errors.append("%s: no flag named in backticks" % where)
        values = []
        for flag in flags:
            kind, _, ident = flag.partition(":")
            if flag.startswith("data/"):
                value, problem = json_value(flag, read, cache)
                if problem:
                    errors.append("%s: %s" % (where, problem))
                elif not isinstance(value, bool):
                    errors.append("%s: %s is not true or false" % (where, flag))
                else:
                    values.append(value)
            elif kind == "env" and ident not in code:
                errors.append(
                    "%s: environment name %s appears nowhere in config, apps or scripts"
                    % (where, ident)
                )
            elif kind == "var" and ident not in flows:
                errors.append("%s: repository variable %s appears in no workflow" % (where, ident))
        if state != "ENV" and len(values) == len(flags):
            if state != ("ON" if values and all(values) else "OFF"):
                errors.append("%s: states %s but the data files say otherwise" % (where, state))
        if state == "ENV" and values:
            errors.append("%s: ENV is for rows with no data flag; say ON or OFF" % where)
    lowered = text.lower()
    for word in REQUIRED:
        if word not in lowered:
            errors.append("%s: the inventory never mentions '%s'" % (DOC, word))
    return errors
