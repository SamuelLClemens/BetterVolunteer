"""Migration guard used by check.py: a migration may add to what people entered, never remove or rewrite it without a stated reason."""

import ast
import re

# Operations that can drop, move or rewrite stored data; the rest (CreateModel, AddField, AddIndex, AddConstraint ...) only add.
RISKY = {
    "RemoveField",
    "DeleteModel",
    "RenameField",
    "RenameModel",
    "AlterModelTable",
    "AlterField",
    "RunPython",
    "RunSQL",
    "SeparateDatabaseAndState",
}
# A risky operation is allowed only with this comment on its line or the line above, giving the reason it loses nothing.
MARKER = re.compile(r"#\s*data-safe:\s*\S")


def operation_name(call):
    """`migrations.AlterField(...)` or a directly imported `AlterField(...)`; anything else is not an operation."""
    func = call.func
    return func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", "")


def check_migrations(files, read):
    """Errors for each risky operation in a migration file that lacks the `# data-safe: reason` comment."""
    errors = []
    for rel in files:
        if "/migrations/" not in rel or not rel.endswith(".py") or rel.endswith("__init__.py"):
            continue
        text = read(rel)
        lines = text.splitlines()
        for node in ast.walk(ast.parse(text)):
            if not isinstance(node, ast.Call) or operation_name(node) not in RISKY:
                continue
            here = lines[node.lineno - 1]
            above = lines[node.lineno - 2] if node.lineno > 1 else ""
            if not (MARKER.search(here) or MARKER.search(above)):
                errors.append(
                    "%s:%d: %s can lose stored data; take a backup, prove a restore, then add a '# data-safe: <reason>' comment above it (docs/OPS.md, Data safety)"
                    % (rel, node.lineno, operation_name(node))
                )
    return errors
