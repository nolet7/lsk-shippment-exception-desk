#!/usr/bin/env bash
set -euo pipefail
: "${PROJECT_ID:?Set PROJECT_ID to the existing legacy VM project}"
zone=${ZONE:-us-central1-a}
root=$(cd "$(dirname "$0")/../.." && pwd)
args=(--project="$PROJECT_ID" --zone="$zone" --tunnel-through-iap)
remote=$(gcloud compute ssh lsk-legacy "${args[@]}" --command='mktemp -d /tmp/lsk-poc.XXXXXXXX')
[[ "$remote" =~ ^/tmp/lsk-poc\.[a-zA-Z0-9]+$ ]]
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
git -C "$root" -c core.autocrlf=false -c core.eol=lf archive --format=tar.gz --output="$work/poc.tgz" HEAD -- \
  src data/procedures.json deploy/poc deploy/gcloud/requirements.txt
gcloud compute scp "${args[@]}" "$work/poc.tgz" "lsk-legacy:$remote/poc.tgz"
gcloud compute ssh lsk-legacy "${args[@]}" --command="set -e; cd '$remote'; tar -xzf poc.tgz deploy/poc/install.sh; sudo bash deploy/poc/install.sh '$remote/poc.tgz'; cd /; rm -rf '$remote'"
