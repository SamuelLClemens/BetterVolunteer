"""Tests that docs/OPS.md records the SR2 prices, every Scheduler job and owner step, and the SB1b test website price as an open owner decision."""

import importlib.util
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def _load(name):
    sys.path.insert(0, str(ROOT / "scripts"))
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


scheduler = _load("scheduler")


def test_ops_records_the_price_every_job_and_every_owner_step():
    ops = (ROOT / "docs" / "OPS.md").read_text()
    for job in scheduler.jobs(il=True):
        assert f"`{job['name']}`" in ops, job["name"]
    for needle in (
        "US$0.10",
        "US$0.20",
        "US$0.70",
        "scripts/scheduler-setup.sh",
        "scripts/drill-setup.sh",
        "store-db-secret.sh drill",
        "SCHEDULER_ENABLED",
        "bv_drill",
        "restore_drill",
    ):
        assert needle in ops, needle
    assert not re.search(r"empty Neon database or branch", ops)


def test_ops_records_the_private_test_website_price_as_an_open_owner_decision():
    """SB1b: the price is written down before anything is created, and the decision stays the owner's."""
    ops = (ROOT / "docs" / "OPS.md").read_text()
    section = ops.split("## Private test website: its price", 1)[1].split("\n## ", 1)[0]
    for part in ("Cloud Run", "Neon", "Secret Manager", "Artifact Registry", "Image bucket"):
        assert part in section
    assert "Owner decision (not yet taken)" in section
    assert "nothing is built or created" in ops
