#!/usr/bin/env bash
# Enriches the biggest nonprofits of one city from the free public sources (R3, `manage.py enrich_orgs`) as a one-off Cloud Run job from the live image of that country's instance, then deletes the job. It needs no new secret.
# Run it yourself in the Terminal. Usage: PROJECT_ID=<id> bash scripts/enrich-orgs.sh US --city "New York, NY" [--limit=50] [--site] [--dry-run]
#   (or IL --city "ירושלים"; run --dry-run first and read the list; a second run skips what is already stored)
# Each country writes to its own instance: US to bv-web (bv-* secrets, bv-images-4817), IL to bv-web-il (bv-il-* secrets, bv-images-il-4817).
# The United States job first downloads the IRS index_2025.csv (about 93 MB, apps.irs.gov) into the job's own /tmp; nothing is saved on this computer.
# Time: Israel about 1 s per nonprofit; the United States about 150 s of sizing per city plus about 6 s per nonprofit (about 8 minutes for 50).
set -euo pipefail

die() { printf 'ERROR: %s\n' "$*" >&2; exit 1; }

command -v gcloud >/dev/null || die "gcloud is not on the PATH (try: export PATH=\"\$HOME/google-cloud-sdk/bin:\$PATH\")"
command -v python3 >/dev/null || die "python3 is needed to read the live service's settings"
: "${PROJECT_ID:?Set PROJECT_ID, for example bettervolunteer-prod-4817}"
COUNTRY="${1:-}"
case "$COUNTRY" in
  US) SERVICE=bv-web;    PREFIX=bv;    HOST=bettervolunteer.org;    MEMORY=2Gi ;;
  IL) SERVICE=bv-web-il; PREFIX=bv-il; HOST=il.bettervolunteer.org; MEMORY=1Gi ;;
  *) die "Say which country: US or IL (usage: PROJECT_ID=<id> bash scripts/enrich-orgs.sh US --city \"New York, NY\")" ;;
esac
shift

CITY=""; LIMIT=20; EXTRA=()
while [ "$#" -gt 0 ]; do
  case "$1" in
    --city) [ "$#" -ge 2 ] || die "--city needs a value"; CITY="$2"; shift 2 ;;
    --city=*) CITY="${1#--city=}"; shift ;;
    --limit=*) LIMIT="${1#--limit=}"; shift ;;
    --limit) [ "$#" -ge 2 ] || die "--limit needs a value"; LIMIT="$2"; shift 2 ;;
    --dry-run|--site) EXTRA+=("$1"); shift ;;
    *) die "The only options are --city \"<city>\", --limit=<1 to 500>, --site and --dry-run" ;;
  esac
done
[ -n "$CITY" ] || die "Say which city, as the register writes it: --city \"Austin, TX\" (Hebrew for Israel)"
case "$CITY" in *'~'*) die "A city name cannot contain ~" ;; esac
case "$LIMIT" in ''|*[!0-9]*) die "--limit must be a whole number from 1 to 500" ;; esac
[ "$LIMIT" -ge 1 ] && [ "$LIMIT" -le 500 ] || die "--limit must be a whole number from 1 to 500"

REGION=europe-west1
JOB="${PREFIX}-enrich-orgs"
RUNTIME_EMAIL="${PREFIX}-runtime@${PROJECT_ID}.iam.gserviceaccount.com"
STORED="DATABASE_URL=${PREFIX}-database-url-direct:latest,DJANGO_SECRET_KEY=${PREFIX}-django-secret-key:latest"

# The live image and the instance's plain settings (bucket, country, host): never a secret, those come from Secret Manager above.
LIVE="$(gcloud run services describe "$SERVICE" --region="$REGION" --project="$PROJECT_ID" --format=json)"
IMAGE="$(printf '%s' "$LIVE" | python3 -c 'import json,sys; print(json.load(sys.stdin)["spec"]["template"]["spec"]["containers"][0]["image"])')"
[ -n "$IMAGE" ] || die "Could not read the live image of $SERVICE"
PLAIN="$(printf '%s' "$LIVE" | python3 -c '
import json, sys
env = json.load(sys.stdin)["spec"]["template"]["spec"]["containers"][0].get("env", [])
keep = ("BV_IMAGE_BUCKET", "BV_COUNTRY", "BV_SITE_HOST", "BV_WEBAUTHN_RP_ID")
print("~".join("%s=%s" % (e["name"], e["value"]) for e in env if e["name"] in keep and "value" in e))')"
case "$PLAIN" in *BV_IMAGE_BUCKET=*) ;; *) die "$SERVICE has no BV_IMAGE_BUCKET, so pictures could not be stored; stopping" ;; esac
ENVVARS="^~^DJANGO_ALLOWED_HOSTS=${HOST}~${PLAIN}"

# Arguments go to the job with ~ between them, because a city name holds a comma ("New York, NY").
COMMAND=(manage.py enrich_orgs "$COUNTRY" --city "$CITY" --limit "$LIMIT")
if [ "$COUNTRY" = US ]; then
  COMMAND+=(--index /tmp/index_2025.csv)
  # python -c downloads the index into the job's /tmp, then runs manage.py with the rest of the arguments.
  FETCH='import runpy,shutil,sys,urllib.request as u;f=open("/tmp/index_2025.csv","wb");shutil.copyfileobj(u.urlopen(u.Request("https://apps.irs.gov/pub/epostcard/990/xml/2025/index_2025.csv",headers={"User-Agent":"BetterVolunteerBot/1.0 (+https://bettervolunteer.org/)"}),timeout=300),f);f.close();print("IRS index saved in the job",flush=True);sys.argv=sys.argv[1:];runpy.run_path("manage.py",run_name="__main__")'
  COMMAND=(-c "$FETCH" "${COMMAND[@]}")
fi
COMMAND+=("${EXTRA[@]+"${EXTRA[@]}"}")
ARGS="^~^$(IFS='~'; printf '%s' "${COMMAND[*]}")"

printf '\nCreating a temporary job to enrich %s (%s, at most %s) on %s...\n' "$CITY" "$COUNTRY" "$LIMIT" "$SERVICE"
gcloud run jobs delete "$JOB" --region="$REGION" --project="$PROJECT_ID" --quiet >/dev/null 2>&1 || true
gcloud run jobs create "$JOB" --region="$REGION" --project="$PROJECT_ID" --image="$IMAGE" \
  --service-account="$RUNTIME_EMAIL" --command=python --args="$ARGS" \
  --set-secrets="$STORED" --set-env-vars="$ENVVARS" \
  --memory="$MEMORY" --cpu=1 --max-retries=0 --task-timeout=3600s >/dev/null

printf 'Running it (the United States takes several minutes; this window waits)...\n'
STARTED="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
RESULT=0
gcloud run jobs execute "$JOB" --region="$REGION" --project="$PROJECT_ID" --wait >/dev/null 2>&1 || RESULT=1

sleep 5
printf '\nWhat the job reported (nonprofit numbers and names are public register data):\n'
gcloud logging read "resource.type=cloud_run_job AND resource.labels.job_name=${JOB} AND timestamp>=\"${STARTED}\"" \
  --project="$PROJECT_ID" --limit=600 --order=asc --format='value(textPayload)' 2>/dev/null \
  | grep -v -i -E 'postgres(ql)?://|password' | grep . || printf '(no lines yet: open Cloud Run > Jobs > %s > Logs in the Cloud Console)\n' "$JOB"

gcloud run jobs delete "$JOB" --region="$REGION" --project="$PROJECT_ID" --quiet >/dev/null 2>&1 || true
if [ "$RESULT" = 0 ]; then
  printf '\nDone: see the lines above. The temporary job was deleted.\n'
else
  printf '\nThe job failed (see the lines above). The temporary job was deleted; what was stored stays, and a second run skips it.\n'
  exit 1
fi
