"""When a push to main may reuse the pull request's green guards run (scripts/reuse_guards.py): only when the same files were tested and any doubt runs the full suite."""

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location("reuse_guards", ROOT / "scripts" / "reuse_guards.py")
reuse = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reuse)

REPO = "o/r"
HEAD = "a" * 40  # the new head of main
BEFORE = "b" * 40  # main before the merge
FINAL = "c" * 40  # the pull request's final head
TREE = "d" * 40
OTHER_TREE = "e" * 40


class Api:
    """A fake of the GitHub API: each field can be changed by a test to make one fact go wrong."""

    def __init__(self, **changes):
        self.pull = {
            "number": 7,
            "merged_at": "2026-12-16T01:00:00Z",
            "merge_commit_sha": HEAD,
            "head": {"sha": FINAL},
        }
        self.pulls = [self.pull]
        self.runs = [{"id": 10, "status": "completed", "conclusion": "success"}]
        self.compare = "ahead"
        self.tree_main = TREE
        self.tree_final = TREE
        self.error = None
        self.__dict__.update(changes)

    def __call__(self, path, **fields):
        if self.error:
            raise self.error
        if path.endswith(f"/commits/{HEAD}"):
            return {"parents": [{"sha": BEFORE}], "commit": {"tree": {"sha": self.tree_main}}}
        if path.endswith(f"/commits/{HEAD}/pulls"):
            return self.pulls
        if path.endswith("/guards.yml/runs"):
            assert fields["head_sha"] == FINAL and fields["event"] == "pull_request"
            return {"workflow_runs": self.runs}
        if "/compare/" in path:
            assert path.endswith(f"{BEFORE}...{FINAL}")
            return {"status": self.compare}
        if path.endswith(f"/git/commits/{FINAL}"):
            return {"tree": {"sha": self.tree_final}}
        raise AssertionError(path)


def test_green_run_on_identical_files_of_an_up_to_date_branch_is_reused():
    ok, why = reuse.judge(REPO, HEAD, Api())
    assert ok and "guards run 10 was green" in why


def test_branch_exactly_at_main_is_reused():
    assert reuse.judge(REPO, HEAD, Api(compare="identical"))[0]


@pytest.mark.parametrize(
    ("changes", "words"),
    [
        ({"runs": []}, "no guards run"),  # missing
        ({"runs": [{"id": 10, "status": "completed", "conclusion": "failure"}]}, "failure"),  # red
        ({"runs": [{"id": 10, "status": "in_progress", "conclusion": None}]}, "in_progress"),
        (
            {  # the newest run counts, an older green one does not
                "runs": [
                    {"id": 10, "status": "completed", "conclusion": "success"},
                    {"id": 11, "status": "completed", "conclusion": "cancelled"},
                ]
            },
            "cancelled",
        ),
        (
            {"compare": "behind"},
            "behind main",
        ),  # the branch was not up to date: the tested merge had other files
        ({"compare": "diverged"}, "diverged main"),
        (
            {"tree_final": OTHER_TREE},
            "differ from the tested head",
        ),  # stale: main's files are not the tested ones
        ({"pulls": []}, "not the merge result"),  # a direct push
        (
            {
                "pulls": [
                    {
                        "number": 7,
                        "merged_at": None,
                        "merge_commit_sha": HEAD,
                        "head": {"sha": FINAL},
                    }
                ]
            },
            "not the merge result",
        ),
        (
            {
                "pulls": [
                    {
                        "number": 7,
                        "merged_at": "x",
                        "merge_commit_sha": "f" * 40,
                        "head": {"sha": FINAL},
                    }
                ]
            },
            "not the merge result",
        ),
        ({"error": OSError("HTTP 502")}, "could not be read"),  # an API error
    ],
)
def test_anything_else_runs_the_full_guards(changes, words):
    ok, why = reuse.judge(REPO, HEAD, Api(**changes))
    assert not ok and words in why


def test_two_pull_requests_for_one_commit_are_doubt():
    api = Api()
    api.pulls = [api.pull, dict(api.pull, number=8)]
    assert not reuse.judge(REPO, HEAD, api)[0]


def test_a_malformed_answer_is_doubt_not_a_crash():
    def broken(path, **fields):
        return {}

    assert not reuse.judge(REPO, HEAD, broken)[0]


def test_main_always_exits_zero_and_writes_the_output(tmp_path, monkeypatch):
    out = tmp_path / "out"
    monkeypatch.setenv("GITHUB_REPOSITORY", REPO)
    monkeypatch.setenv("GITHUB_SHA", HEAD)
    monkeypatch.setenv("GITHUB_OUTPUT", str(out))
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(tmp_path / "sum"))
    monkeypatch.setattr(reuse, "judge", lambda repo, head: (False, "doubt"))
    assert reuse.main() == 0
    assert out.read_text() == "reused=false\n"
    monkeypatch.setattr(reuse, "judge", lambda repo, head: (True, "same"))
    assert reuse.main() == 0
    assert out.read_text().endswith("reused=true\n")
