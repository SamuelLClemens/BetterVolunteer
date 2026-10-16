#!/usr/bin/env bash
# One-time Google Cloud setup for Better Volunteer: project, APIs, registry, service accounts, secrets, GitHub OIDC trust, placeholder service and budget alert.
# Run it yourself, never through a chat: it prompts (hidden input) for the two Neon connection strings. Safe to re-run; existing resources are kept.
# Usage: PROJECT_ID=<unique-id> [BILLING_ACCOUNT_ID=<id>] bash scripts/gcp-bootstrap.sh
set -euo pipefail

REGION="${REGION:-europe-west1}"
GITHUB_REPO="${GITHUB_REPO:-SamuelLClemens/BetterVolunteer}"
BUDGET_USD="${BUDGET_USD:-1}"
SERVICE=bv-web
REPOSITORY=bv
RUNTIME_SA=bv-runtime
DEPLOYER_SA=bv-deployer
POOL=github
PROVIDER=bettervolunteer
PLACEHOLDER_IMAGE=us-docker.pkg.dev/cloudrun/container/hello

log() { printf '\n== %s\n' "$*"; }
die() { printf 'ERROR: %s\n' "$*" >&2; exit 1; }
# New service accounts and newly enabled APIs take from seconds to a couple of minutes to be visible to IAM, so these calls are retried (up to 90 seconds).
retry() { local n=0; until "$@"; do n=$((n + 1)); [ "$n" -ge 18 ] && return 1; sleep 5; done; }

command -v gcloud >/dev/null || die "gcloud is not on the PATH (try: export PATH=\"\$HOME/google-cloud-sdk/bin:\$PATH\")"
: "${PROJECT_ID:?Set PROJECT_ID to a globally unique id, for example bettervolunteer-prod-1234}"
[ -n "$(gcloud auth list --filter=status:ACTIVE --format='value(account)')" ] || die "Not signed in: run gcloud auth login first"

if [ -z "${BILLING_ACCOUNT_ID:-}" ]; then
  BILLING_ACCOUNT_ID="$(gcloud billing accounts list --filter=open=true --format='value(name)' | sed 's#.*/##')"
  [ "$(printf '%s\n' "$BILLING_ACCOUNT_ID" | grep -c .)" = 1 ] || die "Found no or several open billing accounts; set BILLING_ACCOUNT_ID"
fi
GITHUB_REPO_ID="${GITHUB_REPO_ID:-$(gh api "repos/$GITHUB_REPO" --jq .id 2>/dev/null || true)}"
[ -n "$GITHUB_REPO_ID" ] || die "Set GITHUB_REPO_ID (the number printed by: gh api repos/$GITHUB_REPO --jq .id)"

RUNTIME_EMAIL="$RUNTIME_SA@$PROJECT_ID.iam.gserviceaccount.com"
DEPLOYER_EMAIL="$DEPLOYER_SA@$PROJECT_ID.iam.gserviceaccount.com"

log "Project and billing"
gcloud projects describe "$PROJECT_ID" >/dev/null 2>&1 || gcloud projects create "$PROJECT_ID" --name="Better Volunteer"
gcloud billing projects link "$PROJECT_ID" --billing-account="$BILLING_ACCOUNT_ID" >/dev/null
PROJECT_NUMBER="$(gcloud projects describe "$PROJECT_ID" --format='value(projectNumber)')"
# Every gcloud call below uses this project without changing your saved gcloud configuration.
# Set only now: as the quota project before the project exists, it makes "projects create" fail with USER_PROJECT_DENIED.
export CLOUDSDK_CORE_PROJECT="$PROJECT_ID" CLOUDSDK_BILLING_QUOTA_PROJECT="$PROJECT_ID"

log "APIs"
gcloud services enable run.googleapis.com artifactregistry.googleapis.com secretmanager.googleapis.com \
  iam.googleapis.com iamcredentials.googleapis.com sts.googleapis.com cloudresourcemanager.googleapis.com \
  billingbudgets.googleapis.com

log "Artifact Registry (keeps the 3 newest images so storage stays inside the free allowance)"
gcloud artifacts repositories describe "$REPOSITORY" --location="$REGION" >/dev/null 2>&1 \
  || retry gcloud artifacts repositories create "$REPOSITORY" --location="$REGION" --repository-format=docker \
       --description="Better Volunteer images"
POLICY="$(mktemp)"
cat > "$POLICY" <<'JSON'
[
  {"name": "keep-newest-three", "action": {"type": "Keep"}, "mostRecentVersions": {"keepCount": 3}},
  {"name": "delete-older", "action": {"type": "Delete"}, "condition": {"tagState": "any", "olderThan": "1d"}}
]
JSON
gcloud artifacts repositories set-cleanup-policies "$REPOSITORY" --location="$REGION" --policy="$POLICY" --no-dry-run
rm -f "$POLICY"

log "Service accounts: $RUNTIME_SA runs the site, $DEPLOYER_SA deploys it"
for sa in "$RUNTIME_SA" "$DEPLOYER_SA"; do
  gcloud iam service-accounts describe "$sa@$PROJECT_ID.iam.gserviceaccount.com" >/dev/null 2>&1 \
    || gcloud iam service-accounts create "$sa" --display-name="Better Volunteer $sa"
done

log "Secrets (values are never shown or saved)"
has_version() { [ -n "$(gcloud secrets versions list "$1" --filter='state=enabled' --limit=1 --format='value(name)')" ]; }
for secret in bv-django-secret-key bv-database-url bv-database-url-direct; do
  gcloud secrets describe "$secret" >/dev/null 2>&1 \
    || gcloud secrets create "$secret" --replication-policy=user-managed --locations="$REGION"
done
if ! has_version bv-django-secret-key; then
  python3 -c 'import secrets; print(secrets.token_urlsafe(64), end="")' | gcloud secrets versions add bv-django-secret-key --data-file=- >/dev/null
fi
prompt_url() { # secret name, description
  if has_version "$1"; then echo "$1 already has a value; keeping it."; return; fi
  local value
  printf 'Paste the Neon %s connection string (hidden input): ' "$2"
  IFS= read -rs value; echo
  case "$value" in postgres://*|postgresql://*) ;; *) die "That is not a PostgreSQL connection string" ;; esac
  printf '%s' "$value" | gcloud secrets versions add "$1" --data-file=- >/dev/null
}
prompt_url bv-database-url "pooled (host contains -pooler)"
prompt_url bv-database-url-direct "direct (host has no -pooler)"
for secret in bv-django-secret-key bv-database-url bv-database-url-direct; do
  retry gcloud secrets add-iam-policy-binding "$secret" --member="serviceAccount:$RUNTIME_EMAIL" \
    --role=roles/secretmanager.secretAccessor --condition=None >/dev/null
done

log "Deployer permissions (least privilege)"
retry gcloud projects add-iam-policy-binding "$PROJECT_ID" --member="serviceAccount:$DEPLOYER_EMAIL" \
  --role=roles/run.developer --condition=None >/dev/null
retry gcloud artifacts repositories add-iam-policy-binding "$REPOSITORY" --location="$REGION" \
  --member="serviceAccount:$DEPLOYER_EMAIL" --role=roles/artifactregistry.writer >/dev/null
retry gcloud iam service-accounts add-iam-policy-binding "$RUNTIME_EMAIL" \
  --member="serviceAccount:$DEPLOYER_EMAIL" --role=roles/iam.serviceAccountUser >/dev/null

log "GitHub OIDC trust: only $GITHUB_REPO (id $GITHUB_REPO_ID) on main may act as $DEPLOYER_SA"
gcloud iam workload-identity-pools describe "$POOL" --location=global >/dev/null 2>&1 \
  || gcloud iam workload-identity-pools create "$POOL" --location=global --display-name="GitHub Actions"
gcloud iam workload-identity-pools providers describe "$PROVIDER" --location=global --workload-identity-pool="$POOL" >/dev/null 2>&1 \
  || gcloud iam workload-identity-pools providers create-oidc "$PROVIDER" --location=global --workload-identity-pool="$POOL" \
       --issuer-uri="https://token.actions.githubusercontent.com" \
       --attribute-mapping="google.subject=assertion.sub,attribute.repository_id=assertion.repository_id,attribute.ref=assertion.ref" \
       --attribute-condition="assertion.repository_id=='$GITHUB_REPO_ID' && assertion.ref=='refs/heads/main'"
retry gcloud iam service-accounts add-iam-policy-binding "$DEPLOYER_EMAIL" --role=roles/iam.workloadIdentityUser \
  --member="principalSet://iam.googleapis.com/projects/$PROJECT_NUMBER/locations/global/workloadIdentityPools/$POOL/attribute.repository_id/$GITHUB_REPO_ID" >/dev/null

log "Placeholder service (the first real deploy replaces the image; this makes the site public)"
gcloud run services describe "$SERVICE" --region="$REGION" >/dev/null 2>&1 \
  || gcloud run deploy "$SERVICE" --region="$REGION" --image="$PLACEHOLDER_IMAGE" --service-account="$RUNTIME_EMAIL" \
       --allow-unauthenticated --port=8080 --cpu=1 --memory=512Mi --min-instances=0 --max-instances=2

log "Budget alert: US\$$BUDGET_USD (it emails the billing admins; it does not stop spending)"
BUDGET_NAME="Better Volunteer US\$$BUDGET_USD"
EXISTING_BUDGETS="$(gcloud billing budgets list --billing-account="$BILLING_ACCOUNT_ID" --format='value(displayName)')"
case "$EXISTING_BUDGETS" in *"$BUDGET_NAME"*) echo "Budget already exists; keeping it." ;; *)
  gcloud billing budgets create --billing-account="$BILLING_ACCOUNT_ID" --display-name="$BUDGET_NAME" \
       --budget-amount="${BUDGET_USD}USD" --filter-projects="projects/$PROJECT_ID" \
       --threshold-rule=percent=0.5 --threshold-rule=percent=1.0 ;;
esac

log "Done. Set these repository variables (they are identifiers, not secrets), then enable deploys:"
echo "gh variable set GCP_PROJECT_ID --repo $GITHUB_REPO --body $PROJECT_ID"
echo "gh variable set GCP_PROJECT_NUMBER --repo $GITHUB_REPO --body $PROJECT_NUMBER"
echo "gh variable set DEPLOY_ENABLED --repo $GITHUB_REPO --body true"
echo "Placeholder URL: $(gcloud run services describe "$SERVICE" --region="$REGION" --format='value(status.url)')"
