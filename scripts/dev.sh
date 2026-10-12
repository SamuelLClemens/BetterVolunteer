#!/usr/bin/env bash
# Local development server: compile translations, apply migrations, then serve on port 8770.
set -euo pipefail
cd "$(dirname "$0")/.."
uv run python scripts/i18n.py compile
uv run python manage.py migrate --noinput
exec uv run python manage.py runserver 8770
