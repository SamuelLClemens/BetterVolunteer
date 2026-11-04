#!/usr/bin/env bash
# Creates (or resets) the staff login for the admin on the live site, with a random password that only you see: it is put on your clipboard, never printed, and the temporary copy in Secret Manager is deleted.
# The admin no longer asks for this password (staff sign in at /en/login/ with the emailed link or a passkey; docs/OPS.md, Owner actions).
# Run it yourself in the Terminal, never through a chat. Usage: PROJECT_ID=<id> STAFF_EMAIL=<address> bash scripts/make-staff-login.sh
set -euo pipefail

die() { printf 'ERROR: %s\n' "$*" >&2; exit 1; }

command -v pbcopy >/dev/null || die "This helper needs macOS (pbcopy)"
command -v openssl >/dev/null || die "openssl is missing"
command -v gcloud >/dev/null || die "gcloud is not on the PATH (try: export PATH=\"\$HOME/google-cloud-sdk/bin:\$PATH\")"
: "${PROJECT_ID:?Set PROJECT_ID, for example bettervolunteer-prod-4817}"
: "${STAFF_EMAIL:?Set STAFF_EMAIL to the address that will sign in to the admin}"
case "$STAFF_EMAIL" in *@*.*) ;; *) die "STAFF_EMAIL does not look like an email address" ;; esac
case "$STAFF_EMAIL" in *[[:space:]]*|*"#"*) die "STAFF_EMAIL must not contain spaces or #" ;; esac

REGION=europe-west1
SERVICE=bv-web
JOB=bv-staff-login
SECRET=bv-staff-bootstrap-password
RUNTIME_EMAIL="bv-runtime@${PROJECT_ID}.iam.gserviceaccount.com"

PASSWORD="$(openssl rand -base64 48 | tr -dc 'A-Za-z0-9' | cut -c1-24)"
[ "${#PASSWORD}" -ge 20 ] || die "Could not make a password; run this again"

printf '\nStoring a temporary copy for the setup job...\n'
gcloud secrets describe "$SECRET" --project="$PROJECT_ID" >/dev/null 2>&1 \
  || gcloud secrets create "$SECRET" --project="$PROJECT_ID" --replication-policy=automatic >/dev/null
printf '%s' "$PASSWORD" | gcloud secrets versions add "$SECRET" --project="$PROJECT_ID" --data-file=- >/dev/null
gcloud secrets add-iam-policy-binding "$SECRET" --project="$PROJECT_ID" --member="serviceAccount:${RUNTIME_EMAIL}" \
  --role=roles/secretmanager.secretAccessor --condition=None >/dev/null

printf '%s' "$PASSWORD" | pbcopy
unset PASSWORD
printf '\nYour new admin password is on the clipboard (it is not shown here).\n'
printf 'The admin no longer asks for it: %s signs in at https://bettervolunteer.org/en/login/ with the emailed link, then opens /en/admin/. You do not need to save it.\n' "$STAFF_EMAIL"
printf 'When you are ready, press Enter. '
read -r _ || true

IMAGE="$(gcloud run services describe "$SERVICE" --region="$REGION" --project="$PROJECT_ID" --format='value(spec.template.spec.containers[0].image)')"
[ -n "$IMAGE" ] || die "Could not read the live image"
CODE='import os; from django.contrib.auth import get_user_model; U = get_user_model(); e = os.environ["STAFF_EMAIL"].strip().lower(); u, created = U.objects.get_or_create(email=e); u.is_staff = True; u.is_superuser = True; u.is_active = True; u.set_password(os.environ["DJANGO_SUPERUSER_PASSWORD"]); u.save(); print("STAFF LOGIN", "created" if created else "updated")'

gcloud run jobs delete "$JOB" --region="$REGION" --project="$PROJECT_ID" --quiet >/dev/null 2>&1 || true
gcloud run jobs create "$JOB" --region="$REGION" --project="$PROJECT_ID" --image="$IMAGE" \
  --service-account="$RUNTIME_EMAIL" --command=python --args="^#^manage.py#shell#-c#${CODE}" \
  --set-secrets="DATABASE_URL=bv-database-url-direct:latest,DJANGO_SECRET_KEY=bv-django-secret-key:latest,DJANGO_SUPERUSER_PASSWORD=${SECRET}:latest" \
  --set-env-vars="^#^DJANGO_ALLOWED_HOSTS=bettervolunteer.org#STAFF_EMAIL=${STAFF_EMAIL}" \
  --memory=512Mi --max-retries=0 --task-timeout=120s >/dev/null
RESULT=0
gcloud run jobs execute "$JOB" --region="$REGION" --project="$PROJECT_ID" --wait >/dev/null 2>&1 || RESULT=1

gcloud run jobs delete "$JOB" --region="$REGION" --project="$PROJECT_ID" --quiet >/dev/null 2>&1 || true
gcloud secrets delete "$SECRET" --project="$PROJECT_ID" --quiet >/dev/null 2>&1 || true
printf '' | pbcopy
if [ "$RESULT" = 0 ]; then
  printf '\nDone: the staff login for %s is ready. Sign in at https://bettervolunteer.org/en/login/ with the emailed link, then open https://bettervolunteer.org/en/admin/.\n' "$STAFF_EMAIL"
else
  printf '\nThe setup job failed. The temporary secret and job were removed. Run this script again; it makes a new password.\n'
  exit 1
fi
echo "The clipboard is now empty."
