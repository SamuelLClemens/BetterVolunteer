"""The migration guard (scripts/check_migrations.py): additions pass; anything that can lose stored data needs a stated reason."""

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location(
    "check_migrations", ROOT / "scripts" / "check_migrations.py"
)
guard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(guard)

REL = "apps/demo/migrations/0002_change.py"


def run(*operations, inline="", imports="from django.db import migrations, models"):
    body = "\n".join(f"        {op},{inline}" for op in operations)
    text = (
        f"{imports}\n\nclass Migration(migrations.Migration):\n    operations = [\n{body}\n    ]\n"
    )
    return guard.check_migrations([REL], lambda rel: text)


ADDITIONS = [
    "migrations.CreateModel(name='X', fields=[])",
    "migrations.AddField(model_name='x', name='y', field=models.TextField(blank=True))",
    "migrations.AddIndex(model_name='x', index=models.Index(fields=['y'], name='ix'))",
    "migrations.AddConstraint(model_name='x', constraint=models.UniqueConstraint(fields=['y'], name='u'))",
]
RISKY_OPERATIONS = [
    "migrations.RemoveField(model_name='x', name='y')",
    "migrations.DeleteModel(name='X')",
    "migrations.RenameField(model_name='x', old_name='y', new_name='z')",
    "migrations.RenameModel(old_name='X', new_name='Z')",
    "migrations.AlterModelTable(name='x', table='z')",
    "migrations.AlterField(model_name='x', name='y', field=models.CharField(max_length=5))",
    "migrations.RunPython(lambda apps, editor: None)",
    "migrations.RunSQL('UPDATE demo_x SET y = 1')",
    "migrations.SeparateDatabaseAndState()",
]


def test_a_migration_that_only_adds_passes():
    assert run(*ADDITIONS) == []


@pytest.mark.parametrize("operation", RISKY_OPERATIONS)
def test_an_operation_that_can_lose_data_fails_without_a_reason(operation):
    errors = run(operation)
    assert len(errors) == 1 and REL in errors[0] and "data-safe" in errors[0]


@pytest.mark.parametrize("operation", RISKY_OPERATIONS)
def test_a_stated_reason_on_the_line_above_lets_it_through(operation):
    text = (
        "from django.db import migrations, models\n\nclass Migration(migrations.Migration):\n"
        f"    operations = [\n        # data-safe: nothing is read or written\n        {operation},\n    ]\n"
    )
    assert guard.check_migrations([REL], lambda rel: text) == []


def test_a_reason_on_the_same_line_counts():
    operation = "migrations.RemoveField(model_name='x', name='y')"
    assert run(operation, inline="  # data-safe: the column was empty everywhere") == []


def test_an_empty_reason_does_not_count():
    operation = "migrations.RemoveField(model_name='x', name='y')"
    assert len(run(operation, inline="  # data-safe:")) == 1


def test_a_directly_imported_operation_is_found():
    imports = "from django.db import migrations\nfrom django.db.migrations import RemoveField"
    assert len(run("RemoveField(model_name='x', name='y')", imports=imports)) == 1


def test_files_outside_migrations_are_ignored():
    text = "migrations.RemoveField(model_name='x', name='y')"
    assert (
        guard.check_migrations(
            ["apps/demo/models.py", "apps/demo/migrations/__init__.py"], lambda rel: text
        )
        == []
    )


def test_every_migration_in_the_project_passes():
    files = [str(p.relative_to(ROOT)) for p in ROOT.glob("apps/*/migrations/*.py")]
    assert files and guard.check_migrations(files, lambda rel: (ROOT / rel).read_text()) == []
