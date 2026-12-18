"""The accessibility guard (scripts/check_a11y.py) passes on the templates and catches an image with no alt and a field partial that lost its wiring."""

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def guard():
    spec = importlib.util.spec_from_file_location("check_a11y", ROOT / "scripts/check_a11y.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_templates_pass():
    assert guard().check_a11y() == []


def test_an_image_without_alt_is_caught(tmp_path):
    module = guard()
    page = tmp_path / "apps/x/templates/x"
    page.mkdir(parents=True)
    (page / "a.html").write_text('<img src="{% static "a.png" %}" width="1" height="1">')
    module.ROOT = tmp_path
    errors = module.check_a11y()
    assert any("img without an alt" in e for e in errors)
    assert any("lost" in e for e in errors)  # no field partial in this folder
