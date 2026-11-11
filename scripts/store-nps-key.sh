#!/usr/bin/env bash
# Stores the National Park Service API key you just copied (macOS clipboard) in Google Secret Manager without ever printing it, lets the daily jobs read it, then empties the clipboard.
# Run it yourself in the Terminal, never through a chat. Usage: PROJECT_ID=<id> bash scripts/store-nps-key.sh   (DRY_RUN=1 checks the clipboard and stores nothing)
set -euo pipefail

die() { printf 'ERROR: %s\n' "$*" >&2; exit 1; }

command -v pbpaste >/dev/null || die "This helper needs macOS (pbpaste)"
command -v gcloud >/dev/null || die "gcloud is not on the PATH (try: export PATH=\"\$HOME/google-cloud-sdk/bin:\$PATH\")"
: "${PROJECT_ID:?Set PROJECT_ID, for example bettervolunteer-prod-4817}"
SECRET=bv-nps-api-key
RUNTIME_EMAIL="bv-runtime@${PROJECT_ID}.iam.gserviceaccount.com"

printf '\nOpen the email from api.data.gov, select only the key (double-click it) and copy it.\n'
printf 'When you have copied it, come back here and press Enter. '
read -r _ || true

VALUE="$(pbpaste)"
case "$VALUE" in *[!A-Za-z0-9]*|"") die "The clipboard does not hold an NPS key (letters and digits only). Copy the key from the email and run this again." ;; esac
case "${#VALUE}" in 40) ;; *) die "The clipboard does not hold an NPS key (40 letters and digits). Copy the key from the email and run this again." ;; esac
case "$VALUE" in *[[:space:]]*) die "The clipboard holds more than one line or has spaces. Copy only the key." ;; esac

if [ "${DRY_RUN:-0}" = 1 ]; then
  printf 'DRY RUN: the clipboard holds something that looks like an NPS key (%s characters). Nothing was stored.\n' "${#VALUE}"
else
  gcloud secrets describe "$SECRET" --project="$PROJECT_ID" >/dev/null 2>&1 \
    || gcloud secrets create "$SECRET" --project="$PROJECT_ID" --replication-policy=automatic >/dev/null
  printf '%s' "$VALUE" | gcloud secrets versions add "$SECRET" --project="$PROJECT_ID" --data-file=- >/dev/null
  gcloud secrets add-iam-policy-binding "$SECRET" --project="$PROJECT_ID" --member="serviceAccount:${RUNTIME_EMAIL}" \
    --role=roles/secretmanager.secretAccessor --condition=None >/dev/null
  printf 'Stored the key in Secret Manager as %s, readable by the daily jobs only.\n' "$SECRET"
fi
printf '' | pbcopy
echo "The clipboard is now empty."
