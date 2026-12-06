#!/usr/bin/env bash
# Run from a Git checkout. Pilot always targets its dedicated Compute Engine instance.
set -euo pipefail
: "${PROJECT_ID:?Set PROJECT_ID to your billing-enabled sandbox project}"
root=$(cd "$(dirname "$0")/../.." && pwd)
export LSK_INSTANCE=lsk-pilot
export ZONE=${ZONE:-us-central1-a}

echo "Phase 1/2: provision the pilot VM and deploy the Operations system of record."
bash "$root/deploy/gcloud/deploy.sh"

echo "Phase 2/2: deploy the read-only FDE desk and verify its authenticated pages."
bash "$root/deploy/poc/deploy.sh"

echo 'Pilot deployed. See deploy/pilot/README.md for access, seed data, and the acceptance walkthrough.'
