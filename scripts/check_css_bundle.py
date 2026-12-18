"""CSS bundle guard used by check.py: static/css/bundle.css equals what scripts/build_css.py builds from its sources, and base.html links the bundle in place of the shared sheets."""

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = "apps/core/templates/core/base.html"


def _builder():
    spec = importlib.util.spec_from_file_location("build_css", ROOT / "scripts" / "build_css.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def check_css_bundle(files, read):
    builder = _builder()
    errors = []
    if builder.OUT not in files:
        return ["%s is missing: run uv run python scripts/build_css.py and commit it" % builder.OUT]
    if read(builder.OUT) != builder.build(ROOT):
        errors.append(
            "%s is stale: run uv run python scripts/build_css.py and commit it" % builder.OUT
        )
    base = read(BASE)
    if "'css/bundle.css'" not in base:
        errors.append("%s must link css/bundle.css" % BASE)
    for rel in builder.ORDER:
        name = rel.split("/static/", 1)[-1] if rel.startswith("apps/") else rel[len("static/") :]
        if "'%s'" % name in base:
            errors.append("%s still links %s, which the bundle carries" % (BASE, name))
    return errors
