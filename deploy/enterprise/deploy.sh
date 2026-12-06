#!/usr/bin/env bash
set -euo pipefail
: "${PROJECT_ID:?Set the enterprise staging project}"
: "${GKE_CLUSTER:?Set the GKE Autopilot cluster}"
: "${GKE_LOCATION:?Set the cluster location}"
: "${CLOUD_SQL_INSTANCE:?Set PROJECT:REGION:INSTANCE}"
: "${IAP_AUDIENCE:?Set the exact signed JWT audience of the IAP backend}"
: "${ENTERPRISE_IMAGE_REPO:?Set REGION-docker.pkg.dev/PROJECT/REPOSITORY}"
: "${ENTERPRISE_RUNTIME_SA:?Set the workload identity Google service account}"
export PROJECT_ID CLOUD_SQL_INSTANCE IAP_AUDIENCE ENTERPRISE_RUNTIME_SA
export VERTEX_LOCATION=${VERTEX_LOCATION:-us-central1}
: "${VERTEX_MODEL:?Select an active tool-capable Gemini model in VERTEX_LOCATION}"
export VERTEX_MODEL
root=$(cd "$(dirname "$0")/../.." && pwd)
stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT
commit=$(git -C "$root" rev-parse HEAD)
git -C "$root" archive "$commit" -- src data deploy/enterprise | tar -x -C "$stage"
mv "$stage/deploy/enterprise/Dockerfile" "$stage/Dockerfile"
mv "$stage/deploy/enterprise/requirements.txt" "$stage/requirements.txt"
export ENTERPRISE_IMAGE="$ENTERPRISE_IMAGE_REPO/shipment-desk:$commit"
gcloud builds submit "$stage" --project="$PROJECT_ID" --tag="$ENTERPRISE_IMAGE"
gcloud container clusters get-credentials "$GKE_CLUSTER" --project="$PROJECT_ID" --location="$GKE_LOCATION"
kubectl get namespace lsk-enterprise >/dev/null
kubectl -n lsk-enterprise get secret lsk-runtime >/dev/null
envsubst '$PROJECT_ID $VERTEX_LOCATION $VERTEX_MODEL $ENTERPRISE_IMAGE $CLOUD_SQL_INSTANCE $IAP_AUDIENCE $ENTERPRISE_RUNTIME_SA' \
  < "$stage/deploy/enterprise/workload.yaml" | kubectl -n lsk-enterprise apply -f -
kubectl -n lsk-enterprise rollout status deployment/shipment-desk --timeout=300s
