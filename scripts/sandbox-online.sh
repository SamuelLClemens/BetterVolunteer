#!/usr/bin/env bash
# The private online test website (slice SB1b, docs/OPS.md "Private test website: setup"): creates its secrets and service account, deploys it from production's serving image and seeds it.
# Usage: bash scripts/sandbox-online.sh setup|deploy|seed|copy-password [--apply]
#   setup          three empty secrets, the Django key and the shared password (generated here, never printed; the password goes to the clipboard), a service account that reads only those three
#   deploy         the Cloud Run service bv-sandbox (debug off, min instances 0) on the image bv-web serves now, behind the shared password
#   seed           a Cloud Run job that runs migrate, createcachetable and seed_sandbox on the test database (it refuses a database with real people)
#   copy-password  copies the shared password to the clipboard again, never printing it
# Without --apply nothing is created: the commands are only printed. The database address goes in by hand: bash scripts/store-db-secret.sh sandbox
set -euo pipefail

die() { printf 'ERROR: %s\n' "$*" >&2; exit 1; }

STEP="${1:-}"
DRY=1
case "${2:-}" in "") ;; --apply) DRY=0 ;; *) die "The only option is --apply" ;; esac

PROJECT_ID="${PROJECT_ID:-bettervolunteer-prod-4817}"
REGION=europe-west1
SERVICE=bv-sandbox
JOB=bv-sandbox-seed
SA_NAME=bv-sandbox-runtime
SA="${SA_NAME}@${PROJECT_ID}.iam.gserviceaccount.com"
S_DB=bv-sandbox-database-url
S_KEY=bv-sandbox-django-key
S_PASS=bv-sandbox-password
[ -d "$HOME/google-cloud-sdk/bin" ] && PATH="$HOME/google-cloud-sdk/bin:$PATH"  # serving_image.py calls gcloud by name
GCLOUD="$(command -v gcloud)" || die "gcloud is not installed"

run() {
  if [ "$DRY" = 1 ]; then printf 'would run: gcloud %s\n' "$*"; else "$GCLOUD" "$@"; fi
}

# The two addresses Cloud Run gives a service (the stable one first: it becomes SITE_HOST); the second is the older hashed form of this project.
hosts() {
  local number legacy
  number="$("$GCLOUD" projects describe "$PROJECT_ID" --format='value(projectNumber)')"
  legacy="$("$GCLOUD" run services describe bv-web --region "$REGION" --project "$PROJECT_ID" --format='value(status.url)')"
  legacy="${legacy#https://bv-web-}"
  printf '%s-%s.%s.run.app,%s-%s' "$SERVICE" "$number" "$REGION" "$SERVICE" "$legacy"
}

common_secrets="DATABASE_URL=${S_DB}:latest,DJANGO_SECRET_KEY=${S_KEY}:latest,BV_SANDBOX_PASSWORD=${S_PASS}:latest"

case "$STEP" in
  setup)
    for s in "$S_DB" "$S_KEY" "$S_PASS"; do
      if "$GCLOUD" secrets describe "$s" --project "$PROJECT_ID" >/dev/null 2>&1; then
        echo "secret $s exists"
      else
        run secrets create "$s" --project "$PROJECT_ID" --replication-policy=user-managed --locations="$REGION"
      fi
    done
    if [ "$DRY" = 0 ]; then
      # A key and a password are added only once: an existing version is kept (signed links and the saved password keep working).
      if [ -z "$("$GCLOUD" secrets versions list "$S_KEY" --project "$PROJECT_ID" --filter=state=enabled --format='value(name)' --limit=1)" ]; then
        python3 -c 'import secrets; print(secrets.token_urlsafe(50), end="")' |
          "$GCLOUD" secrets versions add "$S_KEY" --project "$PROJECT_ID" --data-file=- >/dev/null
        echo "stored a new Django key in $S_KEY (not shown)"
      fi
      if [ -z "$("$GCLOUD" secrets versions list "$S_PASS" --project "$PROJECT_ID" --filter=state=enabled --format='value(name)' --limit=1)" ]; then
        # Five groups of four, no look-alike letters (no 0, o, 1, l, i): easy to type on a phone, about 100 bits.
        PASS="$(python3 -c 'import secrets; a="abcdefghjkmnpqrstuvwxyz23456789"; print("-".join("".join(secrets.choice(a) for _ in range(4)) for _ in range(5)), end="")')"
        printf '%s' "$PASS" | "$GCLOUD" secrets versions add "$S_PASS" --project "$PROJECT_ID" --data-file=- >/dev/null
        printf '%s' "$PASS" | pbcopy
        unset PASS
        echo "stored a new shared password in $S_PASS and copied it to the clipboard (not shown)"
      fi
    else
      echo "would store: a generated Django key in $S_KEY and a generated password in $S_PASS (copied to the clipboard, never printed)"
    fi
    if "$GCLOUD" iam service-accounts describe "$SA" --project "$PROJECT_ID" >/dev/null 2>&1; then
      echo "service account $SA exists"
    else
      run iam service-accounts create "$SA_NAME" --project "$PROJECT_ID" --display-name="Private test website (reads only its own three secrets)"
    fi
    for s in "$S_DB" "$S_KEY" "$S_PASS"; do
      run secrets add-iam-policy-binding "$s" --project "$PROJECT_ID" --member="serviceAccount:$SA" --role=roles/secretmanager.secretAccessor --condition=None
    done
    echo "Next: the owner stores the test database address: bash scripts/store-db-secret.sh sandbox"
    ;;
  deploy | seed)
    IMAGE="${IMAGE:-$(python3 -I "$(dirname "$0")/serving_image.py" bv-web "$REGION" "$PROJECT_ID")}"
    [ -n "$IMAGE" ] || die "No serving image of bv-web found"
    HOSTS="$(hosts)"
    ENVVARS="^@^DJANGO_SETTINGS_MODULE=config.settings.sandbox_web@BV_SANDBOX_HOSTS=${HOSTS}"
    echo "image: $IMAGE"
    echo "hosts: $HOSTS"
    if [ "$STEP" = deploy ]; then
      run run deploy "$SERVICE" --project "$PROJECT_ID" --region "$REGION" --image "$IMAGE" \
        --service-account "$SA" --allow-unauthenticated \
        --port 8080 --cpu 1 --memory 512Mi --cpu-boost --concurrency 8 --timeout 60s \
        --min-instances 0 --max-instances 1 \
        --set-secrets "$common_secrets" --set-env-vars "$ENVVARS"
      [ "$DRY" = 1 ] || "$GCLOUD" run services describe "$SERVICE" --project "$PROJECT_ID" --region "$REGION" --format='value(status.url)'
    else
      run run jobs deploy "$JOB" --project "$PROJECT_ID" --region "$REGION" --image "$IMAGE" \
        --service-account "$SA" \
        --command sh --args "^@^-c@python manage.py migrate --noinput && python manage.py createcachetable && python manage.py seed_sandbox" \
        --set-secrets "$common_secrets" --set-env-vars "$ENVVARS" \
        --memory 1Gi --max-retries 0 --task-timeout 900s
      run run jobs execute "$JOB" --project "$PROJECT_ID" --region "$REGION" --wait
    fi
    ;;
  copy-password)
    "$GCLOUD" secrets versions access latest --secret="$S_PASS" --project "$PROJECT_ID" | pbcopy
    echo "The shared password is on the clipboard (not shown)."
    ;;
  *) die "Say which step: setup, deploy, seed or copy-password" ;;
esac
