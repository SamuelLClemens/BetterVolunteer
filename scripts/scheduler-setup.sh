#!/usr/bin/env bash
# Creates, pauses and removes the Cloud Scheduler jobs that start the backup (every 6 hours), the three daily jobs and the restore drill (slice SR2, docs/OPS.md, Scheduled jobs and the restore drill). Safe to repeat: each job is found by name and updated, never duplicated.
# Usage: [WITH_IL=1] bash scripts/scheduler-setup.sh <apply|pause|resume|remove|list> [--apply]
# Without --apply nothing is run: the commands are only printed (no gcloud call, no login needed). `list` only reads. WITH_IL=1 adds the Israeli instance.
# The jobs are defined in scripts/scheduler/schedule.json and rendered by scripts/scheduler.py. Billable: see the price in docs/OPS.md before running with --apply.
set -euo pipefail

die() { printf 'ERROR: %s\n' "$*" >&2; exit 1; }

ACTION="${1:-}"
case "$ACTION" in apply|pause|resume|remove|list) ;; *) die "Use one of: apply, pause, resume, remove, list (add --apply to run it)" ;; esac
DRY=1
[ "${2:-}" = "--apply" ] && DRY=0

PROJECT_ID="${PROJECT_ID:-bettervolunteer-prod-4817}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
GCLOUD="$(command -v gcloud || echo "$HOME/google-cloud-sdk/bin/gcloud")"
REGION="$(python3 -I -c 'import json,sys; print(json.load(open(sys.argv[1]))["region"])' "$HERE/scheduler/schedule.json")"
TZONE="$(python3 -I -c 'import json,sys; print(json.load(open(sys.argv[1]))["time_zone"])' "$HERE/scheduler/schedule.json")"
SA_NAME="$(python3 -I -c 'import json,sys; print(json.load(open(sys.argv[1]))["service_account"])' "$HERE/scheduler/schedule.json")"
SA="${SA_NAME}@${PROJECT_ID}.iam.gserviceaccount.com"
ROLE="roles/run.jobsExecutorWithOverrides"
IL_FLAG=""; [ "${WITH_IL:-0}" = 1 ] && IL_FLAG="--il"

# Prints the command (dry run) or runs it.
# Printed with %q so a line can be pasted into a shell. gcloud reads no stdin here: the job loops below are fed through one.
g() { if [ "$DRY" = 1 ]; then printf '+ gcloud'; printf ' %q' "$@"; printf '\n'; else "$GCLOUD" "$@" </dev/null; fi; }
[ "$DRY" = 0 ] && { command -v "$GCLOUD" >/dev/null || die "gcloud is not on the PATH (try: export PATH=\"\$HOME/google-cloud-sdk/bin:\$PATH\")"; }
printf 'Project %s, region %s, action %s, %s\n' "$PROJECT_ID" "$REGION" "$ACTION" "$([ "$DRY" = 1 ] && echo 'DRY RUN (nothing is changed; add --apply to run it)' || echo 'APPLYING')"

# One tab-separated line per job: name, cron, Cloud Run job, comma-joined argument override ("-" for none).
JOBS="$(python3 -I "$HERE/scheduler.py" list $IL_FLAG)"
[ -n "$JOBS" ] || die "scheduler.py listed no jobs"

exists() { [ "$DRY" = 0 ] && "$GCLOUD" scheduler jobs describe "$1" --location "$REGION" --project "$PROJECT_ID" </dev/null >/dev/null 2>&1; }

apply_job() {
  local name="$1" cron="$2" run_job="$3" args="$4" body
  body="$(python3 -I "$HERE/scheduler.py" render "$name" $IL_FLAG | python3 -I -c 'import json,sys; print(json.load(sys.stdin)["body"])')"
  # The scheduler account may start this one Cloud Run job, with an argument override, and nothing else.
  g run jobs add-iam-policy-binding "$run_job" --region "$REGION" --project "$PROJECT_ID" --member "serviceAccount:${SA}" --role "$ROLE" --quiet
  local verb=create; exists "$name" && verb=update
  [ "$DRY" = 1 ] && verb="create (or update when it exists)"
  g scheduler jobs "${verb%% *}" http "$name" --location "$REGION" --project "$PROJECT_ID" \
    --schedule "$cron" --time-zone "$TZONE" --http-method POST \
    --uri "https://run.googleapis.com/v2/projects/${PROJECT_ID}/locations/${REGION}/jobs/${run_job}:run" \
    --headers "Content-Type=application/json" --message-body "$body" \
    --oauth-service-account-email "$SA" --oauth-token-scope "https://www.googleapis.com/auth/cloud-platform" \
    --max-retry-attempts 1 --attempt-deadline 60s
}

case "$ACTION" in
  list)
    [ "$DRY" = 1 ] && { printf '%s\n' "$JOBS"; exit 0; }
    "$GCLOUD" scheduler jobs list --location "$REGION" --project "$PROJECT_ID" --format='table(name.basename(),schedule,state,lastAttemptTime)' </dev/null
    ;;
  apply)
    g services enable cloudscheduler.googleapis.com --project "$PROJECT_ID"
    if [ "$DRY" = 1 ] || ! "$GCLOUD" iam service-accounts describe "$SA" --project "$PROJECT_ID" </dev/null >/dev/null 2>&1; then
      g iam service-accounts create "$SA_NAME" --project "$PROJECT_ID" --display-name "Starts the scheduled Cloud Run jobs"
    fi
    while IFS="$(printf '\t')" read -r name cron run_job args; do
      apply_job "$name" "$cron" "$run_job" "$args"
    done <<EOF2
$JOBS
EOF2
    ;;
  pause|resume|remove)
    verb="$ACTION"; [ "$ACTION" = remove ] && verb=delete
    while IFS="$(printf '\t')" read -r name _rest; do
      if [ "$verb" = delete ]; then g scheduler jobs delete "$name" --location "$REGION" --project "$PROJECT_ID" --quiet
      else g scheduler jobs "$verb" "$name" --location "$REGION" --project "$PROJECT_ID"; fi
    done <<EOF2
$JOBS
EOF2
    ;;
esac
