"""The two databases of a split: Django aliases made from the NAMES of environment variables (never a connection string in code, output or a file), so the one command can read the United States database and write the Israeli one."""

import hashlib
import os

import dj_database_url
from django.core.management.base import CommandError
from django.db import connections
from django.db.migrations.executor import MigrationExecutor

SOURCE, TARGET = "split_source", "split_target"
SOURCE_ENV, TARGET_ENV = "COUNTRYSPLIT_SOURCE_DATABASE_URL", "COUNTRYSPLIT_TARGET_DATABASE_URL"


def attach(alias, env_name):
    """Register `alias` from the connection string held in the environment variable called `env_name`. Says which variable is missing, never what it holds."""
    url = os.environ.get(env_name, "").strip()
    if not url:
        raise CommandError(f"the environment variable {env_name} is not set")
    try:
        config = dj_database_url.parse(url, conn_max_age=0)
    except Exception as error:  # a malformed address must not be echoed back
        raise CommandError(f"the address in {env_name} is not a database address") from error
    connections.databases[alias] = _finish(config)
    return alias


def _finish(config):
    """Django's own defaults for the keys a connection reads (its handler fills them only for the databases in settings)."""
    for key, value in (
        ("ATOMIC_REQUESTS", False),
        ("AUTOCOMMIT", True),
        ("CONN_MAX_AGE", 0),
        ("CONN_HEALTH_CHECKS", False),
        ("OPTIONS", {}),
        ("TIME_ZONE", None),
        ("TEST", {}),
    ):
        config.setdefault(key, value)
    for key in ("NAME", "USER", "PASSWORD", "HOST", "PORT"):
        config.setdefault(key, "")
    for key in ("CHARSET", "COLLATION", "MIGRATE", "MIRROR", "NAME"):
        config["TEST"].setdefault(key, True if key == "MIGRATE" else None)
    return config


def attach_both(source_env=SOURCE_ENV, target_env=TARGET_ENV):
    attach(SOURCE, source_env)
    attach(TARGET, target_env)
    if fingerprint(SOURCE) == fingerprint(TARGET):
        raise CommandError("the source and the target are the same database: refusing")
    for alias, role in ((SOURCE, "source"), (TARGET, "target")):
        pending = unapplied(alias)
        if pending:
            raise CommandError(
                f"the {role} database has {pending} migration(s) this code has not applied: "
                "run the matching release first (a copy needs the same tables on both sides)"
            )
    return SOURCE, TARGET


def fingerprint(alias):
    """A digest of where a database is (engine, host, port, name), to tell two apart without showing either."""
    s = connections.databases[alias]
    raw = "|".join(str(s.get(k, "")) for k in ("ENGINE", "HOST", "PORT", "NAME"))
    return hashlib.sha256(raw.encode()).hexdigest()


def unapplied(alias):
    """How many migrations this code knows that the database has not run."""
    executor = MigrationExecutor(connections[alias])
    return len(executor.migration_plan(executor.loader.graph.leaf_nodes()))
