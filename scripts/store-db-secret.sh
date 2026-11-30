#!/usr/bin/env bash
# Stores the Neon connection string you just copied (macOS clipboard) in Google Secret Manager without ever printing it, then empties the clipboard.
# Run it yourself, never through a chat. Usage: PROJECT_ID=<id> bash scripts/store-db-secret.sh pooled|direct|drill   (DRY_RUN=1 checks the clipboard and stores nothing)
# The Israeli instance (slice CS2) has its own database and its own secrets: add SECRET_PREFIX=bv-il to store into bv-il-database-url and bv-il-database-url-direct. Unset, it is the United States', as before.
set -euo pipefail

die() { printf 'ERROR: %s\n' "$*" >&2; exit 1; }

command -v pbpaste >/dev/null || die "This helper needs macOS (pbpaste)"
command -v gcloud >/dev/null || die "gcloud is not on the PATH (try: export PATH=\"\$HOME/google-cloud-sdk/bin:\$PATH\")"
: "${PROJECT_ID:?Set PROJECT_ID, for example bettervolunteer-prod-1234}"
KIND="${1:-}"
PREFIX="${SECRET_PREFIX:-bv}"
case "$PREFIX" in bv) COUNTRY="United States" ;; bv-il) COUNTRY="Israel" ;; *) die "SECRET_PREFIX must be bv (United States) or bv-il (Israel)" ;; esac
case "$KIND" in
  pooled) SECRET="${PREFIX}-database-url"; WANT="the pooled address: the Connection pooling switch is ON and the host contains -pooler" ;;
  direct) SECRET="${PREFIX}-database-url-direct"; WANT="the direct address: the Connection pooling switch is OFF and the host has no -pooler" ;;
  drill) SECRET="${PREFIX}-drill-database-url"; WANT="the direct address of the empty drill database (Connection pooling OFF, no -pooler in the host, and the database name in the address contains drill; slice SR2)" ;;
  *) die "Say which one: pooled, direct or drill" ;;
esac

printf '\nThis stores the %s database address (secret %s).\n' "$COUNTRY" "$SECRET"
printf 'In Neon, open the %s project, click Connect, and copy %s.\n' "$COUNTRY" "$WANT"
printf 'When you have clicked the Copy button, come back here and press Enter. '
read -r _ || true

VALUE="$(pbpaste)"
case "$VALUE" in postgres://*|postgresql://*) ;; *) die "The clipboard does not hold a PostgreSQL address. Copy it from Neon's Connect dialog and run this again." ;; esac
case "$VALUE" in *[[:space:]]*) die "The clipboard holds more than one line or has spaces. Copy only the address." ;; esac

# Only the host (a server name, not a secret) is shown, so you can check it.
HOST="${VALUE#*@}"; HOST="${HOST%%[/?]*}"
case "$HOST" in *eu-central-1*) ;; *) die "Host $HOST is not in Frankfurt (eu-central-1). The plan needs a Frankfurt project." ;; esac
# The restore drill refuses any database not named for it (apps/core/drill.py): catch a wrong paste here too.
if [ "$KIND" = drill ]; then
  DBNAME="${VALUE#*@}"; DBNAME="${DBNAME#*/}"; DBNAME="${DBNAME%%[?]*}"
  case "$DBNAME" in *drill*) ;; *) die "The database name in that address does not contain 'drill'. Make an empty database called bv_drill in the drill project and copy its address." ;; esac
  case "$HOST" in *-pooler*) die "That is the pooled address (host has -pooler). The drill runs migrate: switch Connection pooling OFF and copy again." ;; esac
fi
case "$KIND:$HOST" in
  pooled:*-pooler*|direct:*-pooler*) [ "$KIND" = pooled ] || die "That is the pooled address (host has -pooler). Switch Connection pooling OFF and copy again." ;;
  pooled:*) die "That is the direct address (no -pooler in the host). Switch Connection pooling ON and copy again." ;;
esac

if [ "${DRY_RUN:-0}" = 1 ]; then
  printf 'DRY RUN: the %s address looks right (host %s). Nothing was stored.\n' "$KIND" "$HOST"
else
  gcloud secrets describe "$SECRET" --project="$PROJECT_ID" >/dev/null 2>&1 || die "The secret $SECRET does not exist yet. Run scripts/setup-il-instance.sh first (docs/OPS.md, Israeli instance), or scripts/drill-setup.sh for the drill secret (docs/OPS.md, Restore drill)."
  printf '%s' "$VALUE" | gcloud secrets versions add "$SECRET" --project="$PROJECT_ID" --data-file=- >/dev/null
  printf 'Stored the %s address in Secret Manager as %s (host %s).\n' "$KIND" "$SECRET" "$HOST"
fi
printf '' | pbcopy
echo "The clipboard is now empty."
