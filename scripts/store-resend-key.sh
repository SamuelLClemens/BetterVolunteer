#!/usr/bin/env bash
# Stores the Resend API key you just copied (macOS clipboard) in Google Secret Manager without ever printing it, lets the site read it, then empties the clipboard.
# Run it yourself in the Terminal, never through a chat. Usage: PROJECT_ID=<id> bash scripts/store-resend-key.sh   (DRY_RUN=1 checks the clipboard and stores nothing)
# The Israeli instance (slice CS2) reads its own secret: add SECRET_PREFIX=bv-il to store into bv-il-resend-api-key, readable by bv-il-runtime only. Unset, it is the United States', as before.
set -euo pipefail

die() { printf 'ERROR: %s\n' "$*" >&2; exit 1; }

command -v pbpaste >/dev/null || die "This helper needs macOS (pbpaste)"
command -v gcloud >/dev/null || die "gcloud is not on the PATH (try: export PATH=\"\$HOME/google-cloud-sdk/bin:\$PATH\")"
: "${PROJECT_ID:?Set PROJECT_ID, for example bettervolunteer-prod-4817}"
PREFIX="${SECRET_PREFIX:-bv}"
case "$PREFIX" in bv|bv-il) ;; *) die "SECRET_PREFIX must be bv (United States) or bv-il (Israel)" ;; esac
SECRET="${PREFIX}-resend-api-key"
RUNTIME_EMAIL="${PREFIX}-runtime@${PROJECT_ID}.iam.gserviceaccount.com"

printf '\nIn Resend, open API Keys, create a key with Sending access for bettervolunteer.org, and click its Copy button.\n'
printf 'When you have copied it, come back here and press Enter. '
read -r _ || true

VALUE="$(pbpaste)"
case "$VALUE" in re_*) ;; *) die "The clipboard does not hold a Resend key (it starts with re_). Copy the key from Resend and run this again." ;; esac
case "$VALUE" in *[[:space:]]*) die "The clipboard holds more than one line or has spaces. Copy only the key." ;; esac

if [ "${DRY_RUN:-0}" = 1 ]; then
  printf 'DRY RUN: the clipboard holds something that looks like a Resend key (%s characters). Nothing was stored.\n' "${#VALUE}"
else
  gcloud secrets describe "$SECRET" --project="$PROJECT_ID" >/dev/null 2>&1 \
    || gcloud secrets create "$SECRET" --project="$PROJECT_ID" --replication-policy=automatic >/dev/null
  printf '%s' "$VALUE" | gcloud secrets versions add "$SECRET" --project="$PROJECT_ID" --data-file=- >/dev/null
  gcloud secrets add-iam-policy-binding "$SECRET" --project="$PROJECT_ID" --member="serviceAccount:${RUNTIME_EMAIL}" \
    --role=roles/secretmanager.secretAccessor --condition=None >/dev/null
  # The Israeli deploy looks the secret up before it starts (metadata only, never the value), so the deploy account may view it.
  [ "$PREFIX" != bv-il ] || gcloud secrets add-iam-policy-binding "$SECRET" --project="$PROJECT_ID" --member="serviceAccount:bv-deployer@${PROJECT_ID}.iam.gserviceaccount.com" \
    --role=roles/secretmanager.viewer --condition=None >/dev/null
  printf 'Stored the key in Secret Manager as %s, readable by the site only.\n' "$SECRET"
fi
printf '' | pbcopy
echo "The clipboard is now empty."
