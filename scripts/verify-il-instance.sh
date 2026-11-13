#!/usr/bin/env bash
# Checks each piece of the Israeli instance with read-only gcloud, gh and dig commands (slice CS2, docs/OPS.md "Israeli instance"). It changes nothing and prints no secret value:
# for a secret it looks only at the metadata (that it exists, has an enabled version, and who may read it).
# Usage: PROJECT_ID=bettervolunteer-prod-4817 bash scripts/verify-il-instance.sh [--deployed]
#   --deployed  also checks the service after its first real deploy (image, BV_COUNTRY, secret references).
# Exit status 0 only when every check passed.
set -uo pipefail

PROJECT_ID="${PROJECT_ID:-bettervolunteer-prod-4817}"
REGION="${REGION:-europe-west1}"
GITHUB_REPO="${GITHUB_REPO:-SamuelLClemens/BetterVolunteer}"
HOST=il.bettervolunteer.org
SERVICE=bv-web-il
PREFIX=bv-il
RUNTIME_EMAIL="${PREFIX}-runtime@${PROJECT_ID}.iam.gserviceaccount.com"
US_RUNTIME_EMAIL="bv-runtime@${PROJECT_ID}.iam.gserviceaccount.com"
DEPLOYER_EMAIL="bv-deployer@${PROJECT_ID}.iam.gserviceaccount.com"
IMAGE_BUCKET=bv-images-il-4817
BACKUP_BUCKET="${PROJECT_ID}-bv-il-backups"
export PATH="$HOME/google-cloud-sdk/bin:$PATH"
command -v gcloud >/dev/null || { echo "ERROR: gcloud is not on the PATH"; exit 2; }
[ -n "$(gcloud auth list --filter=status:ACTIVE --format='value(account)' 2>/dev/null)" ] || { echo "ERROR: not signed in: run gcloud auth login"; exit 2; }

FAILS=0
pass() { printf 'ok    %s\n' "$*"; }
fail() { printf 'FAIL  %s\n' "$*"; FAILS=$((FAILS + 1)); }
section() { printf '\n== %s\n' "$*"; }
# Only a command that succeeded counts, and only its standard output is read: an error message names the thing it could not find, which must never read as a match.
# expect "what" "text that must appear in the output" command...
expect() { local what="$1" want="$2"; shift 2; local out; if out="$("$@" 2>/dev/null)"; then case "$out" in *"$want"*) pass "$what" ;; *) fail "$what (wanted '$want')" ;; esac; else fail "$what (could not be read: it may not exist)"; fi; }
# role_members ROLE gcloud-get-iam-policy-command...: the members holding ROLE (that command has no --filter, so the JSON is read here).
role_members() { local role="$1"; shift; "$@" --format=json 2>/dev/null | ROLE="$role" python3 -c 'import json, os, sys; d = json.load(sys.stdin); print(" ".join(m for b in d.get("bindings", []) if b.get("role") == os.environ["ROLE"] for m in b.get("members", [])))'; }
# service_env SERVICE NAME: the plain value of an environment variable of the service, or the name of the secret it points at (never a secret's value: Cloud Run holds only the reference).
service_env() { gcloud run services describe "$1" --region="$REGION" --project="$PROJECT_ID" --format=json 2>/dev/null | NAME="$2" python3 -c 'import json, os, sys; d = json.load(sys.stdin); env = d["spec"]["template"]["spec"]["containers"][0].get("env", []); print(" ".join(e.get("value") or e["valueFrom"]["secretKeyRef"]["name"] for e in env if e["name"] == os.environ["NAME"]))'; }
# nonempty "what" command...: the command succeeded and printed something.
nonempty() { local what="$1"; shift; local out; if out="$("$@" 2>/dev/null)" && [ -n "$out" ]; then pass "$what"; else fail "$what (nothing found)"; fi; }
# refuse "what" "text that must NOT appear" command...: a thing that cannot be read is a failure too, so a missing resource never passes.
refuse() { local what="$1" bad="$2"; shift 2; local out; if out="$("$@" 2>/dev/null)"; then case "$out" in *"$bad"*) fail "$what (found '$bad')" ;; *) pass "$what" ;; esac; else fail "$what (could not be read: it may not exist)"; fi; }

section "Service account"
expect "$RUNTIME_EMAIL exists" "$RUNTIME_EMAIL" gcloud iam service-accounts describe "$RUNTIME_EMAIL" --project="$PROJECT_ID" --format='value(email)'
expect "the deploy account may act as it" "$DEPLOYER_EMAIL" gcloud iam service-accounts get-iam-policy "$RUNTIME_EMAIL" --project="$PROJECT_ID" --flatten=bindings --filter='bindings.role=roles/iam.serviceAccountUser' --format='value(bindings.members)'
refuse "it holds no project-wide role" "roles/" gcloud projects get-iam-policy "$PROJECT_ID" --flatten=bindings --filter="bindings.members:serviceAccount:${RUNTIME_EMAIL}" --format='value(bindings.role)'

section "Secrets (metadata only)"
for secret in ${PREFIX}-django-secret-key ${PREFIX}-database-url ${PREFIX}-database-url-direct; do
  expect "$secret exists" "$secret" gcloud secrets describe "$secret" --project="$PROJECT_ID" --format='value(name)'
  nonempty "$secret has an enabled version" gcloud secrets versions list "$secret" --project="$PROJECT_ID" --filter='state=enabled' --limit=1 --format='value(name)'
  expect "$secret: the Israeli runtime may read it" "$RUNTIME_EMAIL" gcloud secrets get-iam-policy "$secret" --project="$PROJECT_ID" --flatten=bindings --filter='bindings.role=roles/secretmanager.secretAccessor' --format='value(bindings.members)'
  refuse "$secret: the United States runtime may not read it" "$US_RUNTIME_EMAIL" gcloud secrets get-iam-policy "$secret" --project="$PROJECT_ID" --format='value(bindings.members)'
  expect "$secret: the deploy account may look at it (viewer)" "$DEPLOYER_EMAIL" gcloud secrets get-iam-policy "$secret" --project="$PROJECT_ID" --flatten=bindings --filter='bindings.role=roles/secretmanager.viewer' --format='value(bindings.members)'
done
# The Israeli runtime must not reach a United States secret.
for secret in bv-django-secret-key bv-database-url bv-database-url-direct; do
  refuse "$secret (United States): the Israeli runtime may not read it" "$RUNTIME_EMAIL" gcloud secrets get-iam-policy "$secret" --project="$PROJECT_ID" --format='value(bindings.members)'
done
if gcloud secrets describe ${PREFIX}-resend-api-key --project="$PROJECT_ID" >/dev/null 2>&1; then
  expect "${PREFIX}-resend-api-key: the Israeli runtime may read it" "$RUNTIME_EMAIL" gcloud secrets get-iam-policy ${PREFIX}-resend-api-key --project="$PROJECT_ID" --format='value(bindings.members)'
else
  echo "note  ${PREFIX}-resend-api-key does not exist (needed only when IL_EMAIL_ENABLED is 1)"
fi

bucket_checks() { # bucket, who may use it and how, lifecycle wanted (none|age90)
  local b="gs://$1"
  expect "$b exists in EUROPE-WEST1" "EUROPE-WEST1" gcloud storage buckets describe "$b" --project="$PROJECT_ID" --format='value(location)'
  expect "$b: uniform access" "True" gcloud storage buckets describe "$b" --project="$PROJECT_ID" --format='value(uniform_bucket_level_access)'
  expect "$b: public access prevention enforced" "enforced" gcloud storage buckets describe "$b" --project="$PROJECT_ID" --format='value(public_access_prevention)'
  expect "$b: soft delete 7 days" "604800" gcloud storage buckets describe "$b" --project="$PROJECT_ID" --format='value(soft_delete_policy.retentionDurationSeconds)'
  refuse "$b: versioning off" "True" gcloud storage buckets describe "$b" --project="$PROJECT_ID" --format='value(versioning_enabled)'
  refuse "$b: nothing public" "allUsers" gcloud storage buckets get-iam-policy "$b" --project="$PROJECT_ID" --format='value(bindings.members)'
  expect "$b: the Israeli runtime has $2" "$RUNTIME_EMAIL" role_members "roles/storage.$2" gcloud storage buckets get-iam-policy "$b" --project="$PROJECT_ID"
  refuse "$b: the United States runtime has no access" "$US_RUNTIME_EMAIL" gcloud storage buckets get-iam-policy "$b" --project="$PROJECT_ID" --format='value(bindings.members)'
  if [ "$3" = none ]; then
    refuse "$b: no lifecycle rule" "action" gcloud storage buckets describe "$b" --project="$PROJECT_ID" --format='value(lifecycle_config)'
  else
    expect "$b: copies removed after 90 days" "90" gcloud storage buckets describe "$b" --project="$PROJECT_ID" --format='value(lifecycle_config.rule[0].condition.age)'
  fi
}
section "Image bucket"
bucket_checks "$IMAGE_BUCKET" objectUser none
section "Backup bucket"
bucket_checks "$BACKUP_BUCKET" objectCreator age90

section "Service"
expect "$SERVICE exists in $REGION" "$SERVICE" gcloud run services describe "$SERVICE" --region="$REGION" --project="$PROJECT_ID" --format='value(metadata.name)'
expect "$SERVICE runs as $RUNTIME_EMAIL" "$RUNTIME_EMAIL" gcloud run services describe "$SERVICE" --region="$REGION" --project="$PROJECT_ID" --format='value(spec.template.spec.serviceAccountName)'
expect "$SERVICE is public (the site is)" "allUsers" gcloud run services get-iam-policy "$SERVICE" --region="$REGION" --project="$PROJECT_ID" --format='value(bindings.members)'

section "Domain $HOST"
expect "the domain mapping points at $SERVICE" "$SERVICE" gcloud beta run domain-mappings describe --domain="$HOST" --region="$REGION" --project="$PROJECT_ID" --format='value(spec.routeName)'
expect "the mapping's certificate is ready" "True" gcloud beta run domain-mappings describe --domain="$HOST" --region="$REGION" --project="$PROJECT_ID" --format='value(status.conditions[0].status)'
if command -v dig >/dev/null; then
  CNAME="$(dig +short CNAME "$HOST" @1.1.1.1 2>/dev/null)"
  case "$CNAME" in ghs.googlehosted.com.) pass "Cloudflare: $HOST is a CNAME to ghs.googlehosted.com" ;; *) fail "Cloudflare: $HOST CNAME is '${CNAME:-missing}', wanted ghs.googlehosted.com. (DNS only, grey cloud)" ;; esac
else
  echo "note  dig is not installed; check the CNAME by hand"
fi

section "GitHub (read only)"
if command -v gh >/dev/null; then
  IL_VAR="$(gh variable get IL_ENABLED --repo "$GITHUB_REPO" 2>/dev/null || true)"
  echo "note  IL_ENABLED is '${IL_VAR:-not set}' (set it to 1 only after every check above passes)"
else
  echo "note  gh is not installed; read IL_ENABLED by hand"
fi

if [ "${1:-}" = "--deployed" ]; then
  section "After the first real deploy"
  refuse "$SERVICE no longer runs the placeholder image" "cloudrun/container/hello" gcloud run services describe "$SERVICE" --region="$REGION" --project="$PROJECT_ID" --format='value(spec.template.spec.containers[0].image)'
  expect "$SERVICE runs an image of this project's registry" "${REGION}-docker.pkg.dev/${PROJECT_ID}/bv/bv-web" gcloud run services describe "$SERVICE" --region="$REGION" --project="$PROJECT_ID" --format='value(spec.template.spec.containers[0].image)'
  expect "$SERVICE: BV_COUNTRY is IL" "IL" service_env "$SERVICE" BV_COUNTRY
  expect "$SERVICE reads the Israeli database secret" "${PREFIX}-database-url" service_env "$SERVICE" DATABASE_URL
  expect "$SERVICE reads the Israeli Django key" "${PREFIX}-django-secret-key" service_env "$SERVICE" DJANGO_SECRET_KEY
  expect "$SERVICE uses the Israeli image bucket" "$IMAGE_BUCKET" service_env "$SERVICE" BV_IMAGE_BUCKET
  for job in ${PREFIX}-migrate ${PREFIX}-backup ${PREFIX}-notify-openings ${PREFIX}-remind-days ${PREFIX}-refresh-feeds; do
    expect "job $job exists" "$job" gcloud run jobs describe "$job" --region="$REGION" --project="$PROJECT_ID" --format='value(metadata.name)'
  done
  refuse "the United States service does not carry BV_COUNTRY=IL" "IL" service_env bv-web BV_COUNTRY
fi

printf '\n'
if [ "$FAILS" = 0 ]; then echo "All checks passed."; else echo "$FAILS check(s) failed."; fi
[ "$FAILS" = 0 ]
