"""The docs-only fast path (scripts/docs_only.py): which files count as docs, how a change is read from git, when a docs-only merge may skip the deploy, and that the docs-only test run holds every test that reads a docs file."""

import ast
import importlib.util
import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location("docs_only", ROOT / "scripts" / "docs_only.py")
docs_only = importlib.util.module_from_spec(spec)
spec.loader.exec_module(docs_only)

DOCS = [
    "docs/OPS.md",
    "docs/images/a.png",
    "README.md",
    "apps/jobs/NOTES.md",
    "apps/core/static/core/vendor/goatcounter/README.md",
    "data/README.md",
]
CODE = [
    "CLAUDE.md",  # not on the list: a rule change runs the full checks
    "data/quests.json",  # switch files flip production behaviour
    "apps/events/data/starters.json",
    "apps/jobs/models.py",
    "apps/jobs/templates/jobs/list.html",
    ".github/workflows/deploy.yml",
    "docsx/a.md",  # only the docs/ folder counts
    "apps/x/MY-README.md",  # only the exact names NOTES.md and README.md count
    "scripts/docs_only.py",
]


@pytest.mark.parametrize("path", DOCS)
def test_these_files_are_docs(path):
    assert docs_only.is_doc(path)


@pytest.mark.parametrize("path", CODE)
def test_these_files_are_code(path):
    assert not docs_only.is_doc(path)


def test_a_change_is_docs_only_when_every_file_in_it_is_docs():
    assert docs_only.docs_only(DOCS)
    assert not docs_only.docs_only([*DOCS, "data/jobs.json"])
    assert not docs_only.docs_only([])  # an empty change is a doubt, not a docs change


def git(cwd, *args):
    return subprocess.run(  # noqa: S603  (a fixed program on a temporary repository)
        ["git", "-c", "user.name=ci", "-c", "user.email=ci@example.com", *args],  # noqa: S607
        cwd=cwd,
        capture_output=True,
        text=True,
        check=True,
    )


@pytest.fixture
def repo(tmp_path):
    git(tmp_path, "init", "-q", "-b", "main")
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "OPS.md").write_text("one\n")
    (tmp_path / "apps").mkdir()
    (tmp_path / "apps" / "models.py").write_text("x = 1\n")
    git(tmp_path, "add", "-A")
    git(tmp_path, "commit", "-q", "-m", "base")
    return tmp_path


def commit(repo, name, text):
    path = repo / name
    path.parent.mkdir(exist_ok=True)
    path.write_text(text)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", name)


def test_a_commit_that_only_touches_docs_reads_as_docs_only_even_with_a_hebrew_name(repo):
    commit(repo, "docs/OPS.md", "two\n")
    commit(repo, "docs/סיכום.md", "three\n")
    files = docs_only.changed_files(cwd=repo)
    assert files == ["docs/סיכום.md"]
    assert docs_only.docs_only(files)


def test_a_merge_commit_is_read_against_its_first_parent(repo):
    git(repo, "switch", "-q", "-c", "feature")
    commit(repo, "docs/OPS.md", "two\n")
    commit(repo, "apps/models.py", "x = 2\n")
    git(repo, "switch", "-q", "main")
    git(repo, "merge", "-q", "--no-ff", "-m", "merge", "feature")
    files = docs_only.changed_files(cwd=repo)
    assert sorted(files) == ["apps/models.py", "docs/OPS.md"]
    assert not docs_only.docs_only(files)


def test_a_file_moved_out_of_docs_is_code(repo):
    git(repo, "mv", "docs/OPS.md", "apps/ops.py")
    git(repo, "commit", "-q", "-m", "move")
    files = docs_only.changed_files(cwd=repo)
    assert sorted(files) == ["apps/ops.py", "docs/OPS.md"]
    assert not docs_only.docs_only(files)


def test_a_file_moved_inside_docs_is_still_docs(repo):
    git(repo, "mv", "docs/OPS.md", "docs/OPS2.md")
    git(repo, "commit", "-q", "-m", "move")
    files = docs_only.changed_files(cwd=repo)
    assert sorted(files) == ["docs/OPS.md", "docs/OPS2.md"]
    assert docs_only.docs_only(files)


def test_only_a_merge_commit_is_read_as_the_whole_change(repo):
    assert not docs_only.is_merge(cwd=repo)
    git(repo, "switch", "-q", "-c", "feature")
    commit(repo, "docs/OPS.md", "two\n")
    git(repo, "switch", "-q", "main")
    git(repo, "merge", "-q", "--no-ff", "-m", "merge", "feature")
    assert docs_only.is_merge(cwd=repo)


def test_the_first_commit_has_no_parent_to_compare_with(repo):
    with pytest.raises(subprocess.CalledProcessError):
        docs_only.changed_files(cwd=repo)


def run_main(monkeypatch, capsys, args, files, runs=(), merge=True):
    monkeypatch.setenv("GITHUB_RUN_ID", "106")
    monkeypatch.setattr(docs_only, "changed_files", lambda: files)
    monkeypatch.setattr(docs_only, "is_merge", lambda: merge)
    monkeypatch.setattr(docs_only, "finished_deploy_runs", lambda: list(runs))
    assert docs_only.main(args) == 0
    return capsys.readouterr().out


def test_the_result_is_printed_and_written_to_the_github_output_file(monkeypatch, capsys, tmp_path):
    target = tmp_path / "output"
    monkeypatch.setenv("GITHUB_OUTPUT", str(target))
    out = run_main(monkeypatch, capsys, ["--github-output"], ["docs/OPS.md"])
    assert "docs_only=true" in out
    assert target.read_text() == "docs_only=true\n"


def test_a_change_that_cannot_be_read_runs_every_check(monkeypatch, capsys):
    def unreadable():
        raise subprocess.CalledProcessError(128, "git")

    monkeypatch.setattr(docs_only, "changed_files", unreadable)
    assert docs_only.main([]) == 0
    out = capsys.readouterr().out
    assert "docs_only=false" in out and "::warning::" in out


def test_a_docs_only_head_that_is_not_a_merge_commit_runs_everything(monkeypatch, capsys):
    out = run_main(
        monkeypatch,
        capsys,
        ["--deploy"],
        ["docs/OPS.md"],
        [{"id": 105, "conclusion": "success"}],
        merge=False,
    )
    assert "docs_only=false" in out and "deploy=true" in out and "not a merge commit" in out


RUNS = [
    {"id": 105, "conclusion": "success"},
    {"id": 104, "conclusion": "cancelled"},  # a pending deploy that a newer run replaced
    {"id": 103, "conclusion": "success"},
]


def test_a_deploy_is_skipped_only_after_a_deploy_that_succeeded():
    assert docs_only.previous_deploy_succeeded(RUNS, 106)
    assert not docs_only.previous_deploy_succeeded(RUNS, 105)  # the run before is cancelled
    assert docs_only.previous_deploy_succeeded(RUNS, 104)
    assert not docs_only.previous_deploy_succeeded(RUNS, 103)  # nothing before it: a doubt
    for conclusion in ("failure", "skipped", "cancelled", None):
        assert not docs_only.previous_deploy_succeeded([{"id": 9, "conclusion": conclusion}], 10)


def test_the_deploy_output_follows_the_change_and_the_deploy_before_it(monkeypatch, capsys):
    docs, code = ["docs/OPS.md"], ["docs/OPS.md", "apps/jobs/models.py"]
    run = lambda files, runs: run_main(monkeypatch, capsys, ["--deploy"], files, runs)  # noqa: E731
    assert "deploy=false" in run(docs, RUNS[:1])
    assert "deploy=true" in run(docs, RUNS[1:])  # the run before was cancelled: deploy the head
    assert "deploy=true" in run(code, RUNS[:1])  # code always deploys
    assert "deploy=true" in run(docs, [])  # no earlier run to rely on


def test_a_deploy_list_that_cannot_be_read_deploys(monkeypatch, capsys):
    def unreadable():
        raise subprocess.CalledProcessError(1, "gh")

    monkeypatch.setenv("GITHUB_RUN_ID", "106")
    monkeypatch.setattr(docs_only, "changed_files", lambda: ["docs/OPS.md"])
    monkeypatch.setattr(docs_only, "is_merge", lambda: True)
    monkeypatch.setattr(docs_only, "finished_deploy_runs", unreadable)
    assert docs_only.main(["--deploy"]) == 0
    out = capsys.readouterr().out
    assert "deploy=true" in out and "::warning::" in out


def test_the_tests_option_prints_the_listed_files_and_they_exist(capsys):
    assert docs_only.main(["--tests"]) == 0
    printed = capsys.readouterr().out.split()
    assert printed == list(docs_only.DOCS_TESTS)
    assert all((ROOT / name).is_file() for name in printed)


DOC_PATH = re.compile(r"^docs(/|$)|\.md$")


def strings_outside_docstrings(tree):
    owners = (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)
    docstrings = {
        id(node.body[0].value)
        for node in ast.walk(tree)
        if isinstance(node, owners)
        and node.body
        and isinstance(node.body[0], ast.Expr)
        and isinstance(node.body[0].value, ast.Constant)
    }
    return [
        node.value
        for node in ast.walk(tree)
        if isinstance(node, ast.Constant)
        and isinstance(node.value, str)
        and id(node) not in docstrings
    ]


def test_every_test_that_reads_a_docs_file_is_run_by_the_docs_only_path():
    readers = set()
    for path in sorted(ROOT.glob("apps/*/tests/**/test_*.py")):
        if path == Path(__file__).resolve():
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        if any(DOC_PATH.search(text) for text in strings_outside_docstrings(tree)):
            readers.add(str(path.relative_to(ROOT)))
    missing = sorted(readers - set(docs_only.DOCS_TESTS))
    assert not missing, (
        f"add to DOCS_TESTS in scripts/docs_only.py, or a docs-only change skips them: {missing}"
    )
