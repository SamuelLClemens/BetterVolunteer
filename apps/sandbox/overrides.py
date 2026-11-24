"""Force the held switches ON in the sandbox: while the sandbox setting is on, reading a data/<name>.json file returns it with the paths listed in data/sandbox/overrides.json set to true, whichever module reads it (data.load and every config module read through Path.read_text)."""

import json
from pathlib import Path

from django.conf import settings

DATA = Path(settings.BASE_DIR) / "data"
FILE = DATA / "sandbox" / "overrides.json"


def spec():
    return json.loads(FILE.read_text(encoding="utf-8"))


def force(name, value, force_on=None):
    """`value` (a parsed data file called `name`) with its listed switches true."""
    force_on = spec()["force_on"] if force_on is None else force_on
    for path in force_on.get(name, []):
        *walk, last = path.split(".")
        node = value
        for step in walk:
            node = node[int(step)] if isinstance(node, list) else node[step]
        node[last] = True
    return value


def install():
    """Wrap Path.read_text once: a top-level data/*.json file comes back with the switches forced."""
    if getattr(Path.read_text, "_sandbox", False):
        return
    original = Path.read_text
    force_on = spec()["force_on"]

    def read_text(self, *args, **kwargs):
        text = original(self, *args, **kwargs)
        if self.suffix == ".json" and self.parent == DATA and self.stem in force_on:
            return json.dumps(force(self.stem, json.loads(text), force_on))
        return text

    read_text._sandbox = True
    Path.read_text = read_text
