"""The held switches: every true/false value in data/*.json is forced ON by data/sandbox/overrides.json or named as intentionally excluded with a reason, and the loader applies the file only under the sandbox settings."""

import json
import os
import subprocess
import sys
from pathlib import Path

from apps.sandbox import overrides

ROOT = Path(__file__).resolve().parents[3]
SPEC = json.loads((ROOT / "data" / "sandbox" / "overrides.json").read_text(encoding="utf-8"))
NEVER_ON = {
    ("revenue", "ads_enabled"),
    ("revenue", "adfree_enabled"),
    ("launch", "money_donations_open"),
    ("giving", "donation_pay_enabled"),
}


def bool_paths(node, prefix=""):
    if isinstance(node, dict):
        for key, value in node.items():
            yield from bool_paths(value, f"{prefix}{key}.")
    elif isinstance(node, list):
        for index, value in enumerate(node):
            yield from bool_paths(value, f"{prefix}{index}.")
    elif isinstance(node, bool):
        yield prefix[:-1]


def test_every_switch_is_forced_on_or_excluded_with_a_reason():
    unplaced = []
    for file in sorted((ROOT / "data").glob("*.json")):
        name = file.stem
        forced = set(SPEC["force_on"].get(name, []))
        excluded = SPEC["intentionally_excluded"].get(name, {})
        for path in bool_paths(json.loads(file.read_text(encoding="utf-8"))):
            if path not in forced and not excluded.get(path):
                unplaced.append(f"{name}.json {path}")
    assert not unplaced, (
        "Add each value to force_on or intentionally_excluded (with a reason) in "
        f"data/sandbox/overrides.json: {unplaced}"
    )


def test_overrides_name_only_values_that_exist_and_nothing_twice():
    for name, paths in {**SPEC["force_on"], **SPEC["intentionally_excluded"]}.items():
        existing = set(bool_paths(json.loads((ROOT / "data" / f"{name}.json").read_text("utf-8"))))
        assert set(paths) <= existing, f"{name}: {set(paths) - existing}"
    for name, paths in SPEC["force_on"].items():
        assert not set(paths) & set(SPEC["intentionally_excluded"].get(name, {})), name


def test_payment_sponsor_ads_and_ad_free_membership_are_never_forced_on():
    forced = {(name, path) for name, paths in SPEC["force_on"].items() for path in paths}
    assert not forced & NEVER_ON
    assert all(
        SPEC["intentionally_excluded"]["revenue"][k] for k in ("ads_enabled", "adfree_enabled")
    )


def test_force_sets_the_listed_paths_to_true():
    value = {"lists": {"a": {"enabled": False}}, "x": False}
    out = overrides.force("demo", value, {"demo": ["lists.a.enabled"]})
    assert out == {"lists": {"a": {"enabled": True}}, "x": False}


def test_fill_sets_sample_content_and_the_about_page_opens_under_it():
    value = {"about": {"mission": {}, "people": []}}
    out = overrides.fill(
        "about", value, {"about": {"about.mission": {"en": "Hi"}, "about.people": [1]}}
    )
    assert out == {"about": {"mission": {"en": "Hi"}, "people": [1]}}
    sample = SPEC["set"]["about"]
    assert sample["about.mission"]["en"] and all(
        p["name"] and p["role"]["en"] for p in sample["about.people"]
    )
    assert "example" not in json.dumps(sample), "no address, no real person: a name and a role only"
    assert not set(SPEC["set"]) - set(SPEC["force_on"]), "a sample for a file the sandbox forces ON"


def test_the_environment_switches_are_on_under_the_sandbox_settings():
    import config.settings.sandbox as sb

    assert (sb.INVITE_ONLY, sb.NONPROFIT_OPEN, sb.HOURS_REPORT_OPEN) == (False, True, True)


def test_the_loader_forces_switches_only_under_the_sandbox_settings():
    assert run_code("config.settings.dev") == [False, False, False]
    assert run_code("config.settings.sandbox") == [True, False, True]


def test_the_about_page_has_its_sample_content_only_under_the_sandbox_settings():
    assert run_code("config.settings.dev", ABOUT) == [False, False]
    assert run_code("config.settings.sandbox", ABOUT) == [True, True]


ABOUT = (
    "from apps.pages import public;"
    "print(json.dumps([public.complete('about'), public.is_open('about')]))"
)
CODE = (
    "import django; django.setup();"
    "from apps.core import data; from apps.jobs import config as j; from apps.quests import config as q;"
    "import json;"
    "print(json.dumps([data.load('find')['good_for']['teens'], data.load('revenue')['ads_enabled'],"
    " data.load('supply')['enabled']]))"
)


def run_code(settings_module, code=None):
    """The JSON a short script prints when run under the named settings module in a fresh interpreter."""
    code = CODE if code is None else "import django; django.setup(); import json;" + code
    env = {**os.environ, "DJANGO_SETTINGS_MODULE": settings_module}
    out = subprocess.run(  # noqa: S603
        [sys.executable, "-I", "-c", f"import sys; sys.path.insert(0, {str(ROOT)!r});" + code],
        capture_output=True,
        text=True,
        env=env,
        cwd=ROOT,
        check=True,
    )
    return json.loads(out.stdout.strip().splitlines()[-1])
