#!/usr/bin/env bash
set -euo pipefail
: "${PROJECT_ID:?Set the GCP project}"
: "${SNAPSHOT_URI:?Set gs://bucket/path.db for the approved demo snapshot}"
: "${PILOT_SERVICE_ACCOUNT:?Set the dedicated Cloud Run runtime service account email}"
: "${PILOT_SIGNING_SECRET:?Set the existing Secret Manager secret name}"
region=${REGION:-us-central1}
[[ "$SNAPSHOT_URI" =~ ^gs://[a-z0-9._-]+/[a-zA-Z0-9._/-]+\.db$ ]] || { echo 'Invalid snapshot URI' >&2; exit 1; }
root=$(cd "$(dirname "$0")/../.." && pwd)
stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT
git -C "$root" archive HEAD -- src data deploy/pilot/Dockerfile deploy/pilot/requirements.txt | tar -x -C "$stage"
mv "$stage/deploy/pilot/Dockerfile" "$stage/Dockerfile"
mv "$stage/deploy/pilot/requirements.txt" "$stage/requirements.txt"
gcloud run deploy lsk-pilot-desk --project="$PROJECT_ID" --region="$region" --source="$stage" \
  --no-allow-unauthenticated --invoker-iam-check --service-account="$PILOT_SERVICE_ACCOUNT" \
  --port=8080 --concurrency=8 --max-instances=1 --memory=1Gi --timeout=60 \
  --set-env-vars="LSK_PILOT_SNAPSHOT=$SNAPSHOT_URI,LSK_TELEMETRY_DB=/tmp/lsk-pilot-events.db${OPENROUTER_SECRET:+,LSK_AI_PROVIDER=openrouter,OPENROUTER_MODEL=${OPENROUTER_MODEL:-openai/gpt-4o-mini}}" \
  --set-secrets="REVIEW_PASSWORD=$PILOT_SIGNING_SECRET:latest${OPENROUTER_SECRET:+,OPENROUTER_API_KEY=$OPENROUTER_SECRET:latest}"
