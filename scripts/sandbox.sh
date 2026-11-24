#!/usr/bin/env bash
# Local sandbox: rebuild the made-up world (its own database file, sandbox.sqlite3), then serve it on port 8771 (or the port given as the first argument).
set -euo pipefail
cd "$(dirname "$0")/.."
export DJANGO_SETTINGS_MODULE=config.settings.sandbox
uv run python scripts/i18n.py compile
uv run python manage.py migrate --noinput
uv run python manage.py createcachetable
uv run python manage.py flush --noinput
uv run python manage.py seed_sandbox
echo "Sandbox: http://localhost:${1:-8771}/sandbox/  (Sign in as, Outbox, Clock, Reset)"
exec uv run python manage.py runserver "${1:-8771}"
