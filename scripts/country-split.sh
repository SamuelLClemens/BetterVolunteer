#!/usr/bin/env bash
# Runs `manage.py countrysplit <action> ...` (slice CS3, docs/OPS.md section Country split) with the two database addresses and the two secret keys read straight from Google Secret Manager into the environment of that one command: nothing is printed, written to a file or kept in the shell. Usage: PROJECT_ID=<id> bash scripts/country-split.sh copy --dry-run   (any manage.py arguments follow the action)
set -euo pipefail

die() { printf 'ERROR: %s\n' "$*" >&2; exit 1; }

export PATH="$HOME/google-cloud-sdk/bin:$PATH"
command -v gcloud >/dev/null || die "gcloud is not on the PATH"
command -v uv >/dev/null || die "uv is not on the PATH"
PROJECT_ID="${PROJECT_ID:-bettervolunteer-prod-4817}"
ACTION="${1:-}"
case "$ACTION" in
  copy|verify|purge) NEED="databases keys" ;;
  images) NEED="databases" ;;
  record-backup|restore_check) NEED="" ;;
  *) die "Say what to run: copy, verify, images, purge, record-backup or restore_check" ;;
esac

secret() { gcloud secrets versions access latest --secret="$1" --project="$PROJECT_ID" 2>/dev/null || die "could not read the secret $1 (is the right Google account signed in?)"; }

cd "$(dirname "$0")/.."
case " $NEED " in
  *" databases "*)
    COUNTRYSPLIT_SOURCE_DATABASE_URL="$(secret bv-database-url-direct)"
    COUNTRYSPLIT_TARGET_DATABASE_URL="$(secret bv-il-database-url-direct)"
    export COUNTRYSPLIT_SOURCE_DATABASE_URL COUNTRYSPLIT_TARGET_DATABASE_URL ;;
esac
case " $NEED " in
  *" keys "*)
    COUNTRYSPLIT_SOURCE_SECRET_KEY="$(secret bv-django-secret-key)"
    COUNTRYSPLIT_TARGET_SECRET_KEY="$(secret bv-il-django-secret-key)"
    export COUNTRYSPLIT_SOURCE_SECRET_KEY COUNTRYSPLIT_TARGET_SECRET_KEY ;;
esac
if [ "$ACTION" = "restore_check" ]; then exec uv run python manage.py "$@"; fi  # the existing backup proof, same wrapper so Terminal steps stay the same
exec uv run python manage.py countrysplit "$@"
