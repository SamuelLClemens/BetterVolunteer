"""Guard: every broad except (bare, Exception, BaseException) in app and config code logs, or re-raises (BV2-8)."""
# Used by scripts/check.py. A handler passes when its body re-raises or calls a logger (logger.*, log.*, logging.*, _log.*).
# Log the exception kind or message the code can safely show; never a person's address or other personal data.

import ast

BROAD = {"Exception", "BaseException"}
LOGGERS = {"logger", "log", "logging", "_log", "_logger", "LOG", "LOGGER"}
LOG_METHODS = {"debug", "info", "warning", "warn", "error", "exception", "critical", "log"}
SCOPES = ("apps/", "config/")


def _is_broad(handler):
    kind = handler.type
    if kind is None:
        return True
    names = kind.elts if isinstance(kind, ast.Tuple) else [kind]
    return any(isinstance(n, ast.Name) and n.id in BROAD for n in names)


def _handles(handler):
    for node in ast.walk(ast.Module(body=handler.body, type_ignores=[])):
        if isinstance(node, ast.Raise):
            return True
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr in LOG_METHODS
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id in LOGGERS
        ):
            return True
    return False


def check_excepts(files, read):
    errors = []
    for rel in files:
        if not rel.endswith(".py") or not rel.startswith(SCOPES):
            continue
        if "/tests/" in rel or "/migrations/" in rel:
            continue
        try:
            tree = ast.parse(read(rel))
        except SyntaxError:
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.ExceptHandler) and _is_broad(node) and not _handles(node):
                errors.append(
                    "%s:%d: broad except must log (logger.warning) or re-raise" % (rel, node.lineno)
                )
    return errors
