#!/usr/bin/env bash
# Prepare a dedicated, billable enterprise staging environment. Run in Cloud Shell.
set -euo pipefail
: "${PROJECT_ID:?Set the approved staging project}"
region=${REGION:-us-central1}
cluster=${GKE_CLUSTER:-lsk-enterprise-stage}
instance=${SQL_INSTANCE:-lsk-enterprise-stage}
repository=${ARTIFACT_REPOSITORY:-lsk-enterprise}
runtime="lsk-enterprise-runtime@$PROJECT_ID.iam.gserviceaccount.com"
connection="$PROJECT_ID:$region:$instance"
namespace=lsk-enterprise
root=$(cd "$(dirname "$0")/../.." && pwd)
source "$root/deploy/enterprise/python.sh"
gc=(gcloud --project="$PROJECT_ID" --quiet)
umask 077
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

"${gc[@]}" services enable container.googleapis.com sqladmin.googleapis.com aiplatform.googleapis.com \
  artifactregistry.googleapis.com cloudbuild.googleapis.com iap.googleapis.com iamcredentials.googleapis.com
if ! "${gc[@]}" container clusters describe "$cluster" --location="$region" >/dev/null 2>&1; then
  "${gc[@]}" container clusters create-auto "$cluster" --location="$region" --release-channel=regular
fi
autopilot=$("${gc[@]}" container clusters describe "$cluster" --location="$region" --format='value(autopilot.enabled)')
[[ "${autopilot,,}" == true ]] || { echo 'Target cluster is not GKE Autopilot.' >&2; exit 1; }
"${gc[@]}" container clusters get-credentials "$cluster" --location="$region"
kubectl create namespace "$namespace" --dry-run=client -o yaml | kubectl apply -f -

if ! "${gc[@]}" iam service-accounts describe "$runtime" >/dev/null 2>&1; then
  "${gc[@]}" iam service-accounts create lsk-enterprise-runtime --display-name="LSK enterprise staging workload"
fi
bind_runtime_iam() {
  local delay output
  for delay in 2 4 8 16 32 0; do
    if output=$("${gc[@]}" "$@" 2>&1); then return 0; fi
    if [[ "$delay" == 0 || "$output" != *"$runtime"* || "$output" != *"does not exist"* ]]; then
      printf '%s\n' "$output" >&2
      return 1
    fi
    printf 'Waiting %ss for the new runtime service account to propagate.\n' "$delay" >&2
    sleep "$delay"
  done
}

for role in roles/cloudsql.client roles/aiplatform.user; do
  bind_runtime_iam projects add-iam-policy-binding "$PROJECT_ID" --member="serviceAccount:$runtime" \
    --role="$role" --condition=None >/dev/null
done
bind_runtime_iam iam service-accounts add-iam-policy-binding "$runtime" \
  --member="serviceAccount:$PROJECT_ID.svc.id.goog[$namespace/shipment-desk]" \
  --role=roles/iam.workloadIdentityUser --condition=None >/dev/null
if ! "${gc[@]}" artifacts repositories describe "$repository" --location="$region" >/dev/null 2>&1; then
  "${gc[@]}" artifacts repositories create "$repository" --location="$region" --repository-format=docker
fi
format=$("${gc[@]}" artifacts repositories describe "$repository" --location="$region" --format='value(format)')
[[ "$format" == DOCKER ]] || { echo 'Artifact repository is not a Docker repository.' >&2; exit 1; }

if ! kubectl -n "$namespace" get secret lsk-bootstrap >/dev/null 2>&1; then
  if "${gc[@]}" sql instances describe "$instance" >/dev/null 2>&1; then
    echo 'Existing Cloud SQL instance has no matching bootstrap credentials. Use a new instance name or restore the bootstrap secret.' >&2
    exit 1
  fi
  LSK_BOOTSTRAP_CONNECTION="$connection" "${python_cmd[@]}" - <<'PY' | kubectl -n "$namespace" create -f -
import json
import os
import secrets

print(json.dumps({"apiVersion": "v1", "kind": "Secret", "metadata": {"name": "lsk-bootstrap", "annotations": {
                      "lsk.example/connection": os.environ["LSK_BOOTSTRAP_CONNECTION"]}},
                  "stringData": {key: secrets.token_hex(32) for key in ("admin", "runtime", "ingest", "signing")}}))
PY
fi
owner=$(kubectl -n "$namespace" get secret lsk-bootstrap -o jsonpath='{.metadata.annotations.lsk\.example/connection}')
[[ "$owner" == "$connection" ]] || { echo 'Bootstrap credentials are bound to a different Cloud SQL instance.' >&2; exit 1; }
if ! "${gc[@]}" sql instances describe "$instance" >/dev/null 2>&1; then
  kubectl -n "$namespace" get secret lsk-bootstrap -o jsonpath='{.data.admin}' |
    "${python_cmd[@]}" -c 'import base64,json,sys; print(json.dumps({"--root-password":base64.b64decode(sys.stdin.read()).decode()}))' \
    > "$work/sql-create.json"
  "${gc[@]}" sql instances create "$instance" --region="$region" --database-version=POSTGRES_16 \
    --edition=ENTERPRISE --tier=db-custom-1-3840 --availability-type=zonal --storage-size=20 \
    --deletion-protection --flags-file="$work/sql-create.json"
fi
actual=$("${gc[@]}" sql instances describe "$instance" --format='value(connectionName)')
[[ "$actual" == "$connection" ]] || {
  echo 'Cloud SQL instance does not match the staging connection name.' >&2
  exit 1
}
if ! "${gc[@]}" sql databases describe shipment --instance="$instance" >/dev/null 2>&1; then
  "${gc[@]}" sql databases create shipment --instance="$instance"
fi

"${python_cmd[@]}" "$root/deploy/enterprise/seed_demo.py" > "$work/seed.sql"
kubectl -n "$namespace" create configmap lsk-db-schema \
  --from-file=schema.sql="$root/deploy/enterprise/schema.sql" \
  --from-file=roles.sql="$root/deploy/enterprise/bootstrap-roles.sql" \
  --from-file=seed.sql="$work/seed.sql" \
  --dry-run=client -o yaml | kubectl apply -f -
# New job per bootstrap attempt. DDL and role creation are safe to replay.
export CLOUD_SQL_INSTANCE=$connection ENTERPRISE_RUNTIME_SA=$runtime
"${python_cmd[@]}" "$root/deploy/enterprise/render.py" < "$root/deploy/enterprise/service-account.yaml" |
  kubectl -n "$namespace" apply -f -
job=$("${python_cmd[@]}" "$root/deploy/enterprise/render.py" < "$root/deploy/enterprise/bootstrap-job.yaml" |
  kubectl -n "$namespace" create -f - -o jsonpath='{.metadata.name}')
[[ -n "$job" ]]
kubectl -n "$namespace" wait --for=condition=complete "job/$job" --timeout=360s

if ! kubectl -n "$namespace" get secret lsk-runtime >/dev/null 2>&1; then
  kubectl -n "$namespace" get secret lsk-bootstrap -o json |
    "${python_cmd[@]}" -c 'import base64,json,sys; d=json.load(sys.stdin)["data"]; password=base64.b64decode(d["runtime"]).decode(); print(json.dumps({"apiVersion":"v1","kind":"Secret","metadata":{"name":"lsk-runtime"},"stringData":{"dsn":f"host=127.0.0.1 port=5432 dbname=shipment user=lsk_runtime password={password}","signing":base64.b64decode(d["signing"]).decode()}}))' |
    kubectl -n "$namespace" create -f -
fi
cat <<ENV
Staging bootstrap complete. Export these non-secret settings in your shell:
export PROJECT_ID=$PROJECT_ID
export GKE_CLUSTER=$cluster GKE_LOCATION=$region
export CLOUD_SQL_INSTANCE=$connection
export ENTERPRISE_RUNTIME_SA=$runtime
export ENTERPRISE_IMAGE_REPO=$region-docker.pkg.dev/$PROJECT_ID/$repository
ENV
