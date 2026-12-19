"""BV2-7: a workflow reads the whole git history for secrets, on a schedule and by hand, with a pinned action and a time limit."""

import re
from pathlib import Path

TEXT = (Path(__file__).resolve().parents[3] / ".github/workflows/secret-history.yml").read_text(
    "utf-8"
)
BODY = "\n".join(line for line in TEXT.splitlines() if not line.lstrip().startswith("#"))


def test_it_runs_weekly_and_by_hand_and_never_on_a_push():
    assert "schedule:" in BODY and "workflow_dispatch:" in BODY
    assert "push:" not in BODY and "pull_request:" not in BODY


def test_it_checks_out_every_commit_and_pins_both_actions():
    assert "fetch-depth: 0" in BODY
    uses = re.findall(r"uses:\s*(\S+)", BODY)
    assert len(uses) == 2 and all(re.search(r"@[0-9a-f]{40}$", u) for u in uses)
    assert "gitleaks/gitleaks-action" in BODY


def test_it_has_a_time_limit_read_only_rights_and_uploads_nothing():
    assert re.search(r"timeout-minutes:\s*\d+", BODY)
    assert "contents: read" in BODY and "write" not in BODY
    assert 'GITLEAKS_ENABLE_UPLOAD_ARTIFACT: "false"' in BODY
