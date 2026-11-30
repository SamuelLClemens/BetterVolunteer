#!/usr/bin/env bash
# Creates, tests and removes the Better Volunteer uptime checks and alert policies in Cloud Monitoring (slice SR1, docs/OPS.md, Monitoring and alerts). Safe to repeat: each item is found by its display name and updated, never duplicated.
# Usage: STAFF_EMAIL=<address> bash scripts/alerts-setup.sh <apply|test-start|test-stop|remove> [--apply]
# Without --apply nothing is run: the commands are only printed (no gcloud call, no login needed). The address comes from the environment, goes only into a private temporary file and is never printed, logged or stored in the repository.
set -euo pipefail

die() { printf 'ERROR: %s\n' "$*" >&2; exit 1; }

ACTION="${1:-apply}"
case "$ACTION" in apply|test-start|test-stop|remove) ;; *) die "Use one of: apply, test-start, test-stop, remove (add --apply to run it)" ;; esac
DRY=1
[ "${2:-}" = "--apply" ] && DRY=0

PROJECT_ID="${PROJECT_ID:-bettervolunteer-prod-4817}"
REGION="${REGION:-europe-west1}"
GCLOUD="$(command -v gcloud || echo "$HOME/google-cloud-sdk/bin/gcloud")"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
HOSTS="${ALERT_HOSTS:-bettervolunteer.org il.bettervolunteer.org}"
CHECK_REGIONS="europe,usa-virginia,asia-pacific"
CHANNEL_NAME="bv-alert-staff-email"
POLICIES="uptime 5xx jobs-failed"
TEST_CHECK="bv-alert-test-404"
TEST_PATH="/alert-test-404"
TEST_JOB="bv-alert-test"
SERVICE=bv-web
RUNTIME_EMAIL="bv-runtime@${PROJECT_ID}.iam.gserviceaccount.com"

TMP_FILES=()
trap 'rm -f "${TMP_FILES[@]:-}"' EXIT
# Sets TMP to a new private file. Call it directly, never inside $(...): a subshell would lose the list the exit trap cleans.
mktmp() { TMP="$(umask 077; mktemp)"; TMP_FILES+=("$TMP"); }

# Prints the command (dry run) or runs it. Nothing here ever echoes STAFF_EMAIL.
g() { if [ "$DRY" = 1 ]; then printf '+ gcloud %s\n' "$*"; else "$GCLOUD" "$@"; fi; }
# A lookup by display name: empty in a dry run (no call is made), the resource name otherwise.
find_name() { if [ "$DRY" = 1 ]; then return 0; fi; "$GCLOUD" "$@" --project "$PROJECT_ID" --format='value(name)' | head -n 1; }

[ "$DRY" = 0 ] && { command -v "$GCLOUD" >/dev/null || die "gcloud is not on the PATH (try: export PATH=\"\$HOME/google-cloud-sdk/bin:\$PATH\")"; }
printf 'Project %s, action %s, %s\n' "$PROJECT_ID" "$ACTION" "$([ "$DRY" = 1 ] && echo 'DRY RUN (nothing is changed; add --apply to run it)' || echo 'APPLYING')"

channel_resource() {
  # The email channel: found by display name, created from STAFF_EMAIL only when it does not exist.
  local name
  name="$(find_name beta monitoring channels list --filter="displayName=\"$CHANNEL_NAME\"")"
  if [ -n "$name" ]; then printf '%s' "$name"; return; fi
  if [ "$DRY" = 1 ]; then
    printf '+ gcloud beta monitoring channels create --channel-content-from-file=<private temporary file made from STAFF_EMAIL> --format=value(name)\n' >&2
    printf 'CHANNEL_NAME_FILLED_AT_APPLY'; return
  fi
  : "${STAFF_EMAIL:?Set STAFF_EMAIL to the staff address that receives the alerts}"
  case "$STAFF_EMAIL" in *@*.*) ;; *) die "STAFF_EMAIL does not look like an email address" ;; esac
  case "$STAFF_EMAIL" in *[[:space:]]*|*'"'*|*'\'*|*"#"*) die "STAFF_EMAIL must not contain spaces, quotes, backslashes or #" ;; esac
  # This function runs in a subshell, so the exit trap of the script does not cover this file: remove it here, success or not.
  local file out; file="$(umask 077; mktemp)"
  printf '{"type":"email","displayName":"%s","labels":{"email_address":"%s"}}' "$CHANNEL_NAME" "$STAFF_EMAIL" > "$file"
  # --format=value(name): the default output would echo the address.
  if out="$("$GCLOUD" beta monitoring channels create --project "$PROJECT_ID" --channel-content-from-file="$file" --format='value(name)')"; then
    rm -f "$file"; printf '%s' "$out"
  else
    rm -f "$file"; die "The notification channel could not be created"
  fi
}

ensure_check() {  # display name, host, path
  local found; found="$(find_name monitoring uptime list-configs --filter="displayName=\"$1\"")"
  if [ -n "$found" ]; then printf 'Uptime check %s exists; leaving it as it is.\n' "$1"; return; fi
  g monitoring uptime create "$1" --project "$PROJECT_ID" --resource-type=uptime-url \
    --resource-labels="host=$2,project_id=$PROJECT_ID" --protocol=https --path="$3" --period=1 --timeout=10 \
    --regions="$CHECK_REGIONS" --validate-ssl=true --status-classes=2xx
}

delete_check() {  # display name
  local found; found="$(find_name monitoring uptime list-configs --filter="displayName=\"$1\"")"
  if [ "$DRY" = 1 ]; then g monitoring uptime delete "<id of $1, if it exists>"; return; fi
  if [ -n "$found" ]; then g monitoring uptime delete "${found##*/}" --project "$PROJECT_ID"; else printf 'No uptime check %s.\n' "$1"; fi
}

ensure_policy() {  # short name, channel resource name
  local display="bv-alert-$1" file found
  mktmp; file="$TMP"
  python3 -I "$HERE/alerts.py" render "$1" --channel "$2" > "$file"
  found="$(find_name monitoring policies list --filter="displayName=\"$display\"")"
  if [ -n "$found" ]; then g monitoring policies update "$found" --project "$PROJECT_ID" --policy-from-file="$file"
  else g monitoring policies create --project "$PROJECT_ID" --policy-from-file="$file"; fi
  [ "$DRY" = 1 ] && printf '  (policy %s, rendered: python3 -I scripts/alerts.py render %s)\n' "$display" "$1"
  return 0
}

delete_policy() {  # short name
  local found; found="$(find_name monitoring policies list --filter="displayName=\"bv-alert-$1\"")"
  if [ "$DRY" = 1 ]; then g monitoring policies delete "<name of bv-alert-$1, if it exists>"; return; fi
  if [ -n "$found" ]; then g monitoring policies delete "$found" --project "$PROJECT_ID" --quiet; else printf 'No policy bv-alert-%s.\n' "$1"; fi
}

case "$ACTION" in
  apply)
    CHANNEL="$(channel_resource)"
    for host in $HOSTS; do ensure_check "bv-alert-health-$host" "$host" /health; done
    for p in $POLICIES; do ensure_policy "$p" "$CHANNEL"; done
    printf '\nDone. Next: run "test-start", wait up to 10 minutes for two emails, then run "test-stop".\n' ;;
  test-start)
    ensure_check "$TEST_CHECK" "${HOSTS%% *}" "$TEST_PATH"
    IMAGE="<image of the $SERVICE service>"
    [ "$DRY" = 1 ] || IMAGE="$("$GCLOUD" run services describe "$SERVICE" --project "$PROJECT_ID" --region "$REGION" --format='value(spec.template.spec.containers[0].image)')"
    g run jobs create "$TEST_JOB" --project "$PROJECT_ID" --region "$REGION" --image "$IMAGE" --service-account "$RUNTIME_EMAIL" \
      --max-retries=0 --task-timeout=60s --command=python3 --args="-c,raise SystemExit(1)"
    g run jobs execute "$TEST_JOB" --project "$PROJECT_ID" --region "$REGION"
    printf '\nExpect two emails within 10 minutes: one for %s (the page %s answers 404) and one for the job %s (it exits 1). Then run "test-stop".\n' "$TEST_CHECK" "$TEST_PATH" "$TEST_JOB" ;;
  test-stop)
    delete_check "$TEST_CHECK"
    g run jobs delete "$TEST_JOB" --project "$PROJECT_ID" --region "$REGION" --quiet ;;
  remove)
    for p in $POLICIES; do delete_policy "$p"; done
    for host in $HOSTS; do delete_check "bv-alert-health-$host"; done
    delete_check "$TEST_CHECK"
    g run jobs delete "$TEST_JOB" --project "$PROJECT_ID" --region "$REGION" --quiet
    printf 'The email channel %s is kept; delete it in the console (Monitoring, Alerting, Edit notification channels) if it is no longer wanted.\n' "$CHANNEL_NAME" ;;
esac
