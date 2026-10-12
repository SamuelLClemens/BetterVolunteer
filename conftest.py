"""Test setup: compile translation catalogues before any test renders a page."""

import importlib.util
from pathlib import Path

_spec = importlib.util.spec_from_file_location(
    "i18n_tool", Path(__file__).parent / "scripts" / "i18n.py"
)
_i18n = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_i18n)
_i18n.compile_all(quiet=True)
