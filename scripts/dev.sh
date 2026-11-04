#!/usr/bin/env bash
# Local development server: compile translations, apply migrations, make the cache table, then serve on port 8770.
set -euo pipefail
cd "$(dirname "$0")/.."
uv run python scripts/i18n.py compile
uv run python manage.py migrate --noinput
uv run python manage.py createcachetable
exec uv run python manage.py runserver 8770
