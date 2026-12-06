#!/usr/bin/env bash
set -euo pipefail
: "${PROJECT_ID:?Set PROJECT_ID to the existing legacy VM project}"
zone=${ZONE:-us-central1-a}
name=${LSK_INSTANCE:-lsk-legacy}
[[ "$name" =~ ^lsk-(legacy|pilot)$ ]] || { echo 'Unsupported instance name' >&2; exit 1; }
if [[ "$name" == lsk-pilot ]]; then
  label=$(gcloud compute instances describe "$name" --project="$PROJECT_ID" --zone="$zone" --format='value(labels.application)')
  [[ "${label%$'\r'}" == "$name" ]] || { echo 'Instance is not labeled for this pilot' >&2; exit 1; }
fi
root=$(cd "$(dirname "$0")/../.." && pwd)
args=(--project="$PROJECT_ID" --zone="$zone" --tunnel-through-iap)
commit=$(git -C "$root" rev-parse --short HEAD)
echo "Deploying PoC $commit to $name ($PROJECT_ID, $zone). Creating remote staging directory..."
if ! output=$(gcloud compute ssh "$name" "${args[@]}" --command='dir=$(mktemp -d /tmp/lsk-poc.XXXXXXXX) && echo "LSK_STAGE=$dir"'); then
  echo 'Staging failed: gcloud SSH could not create the directory. Review its diagnostics above.' >&2
  exit 1
fi
remote=''
while IFS= read -r line; do
  line=${line%$'\r'}
  if [[ "$line" == LSK_STAGE=* ]]; then
    if [[ -n "$remote" || ! "$line" =~ ^LSK_STAGE=(/tmp/lsk-poc\.[a-zA-Z0-9]{8})$ ]]; then
      echo 'Staging failed: invalid or duplicate directory marker from SSH.' >&2
      exit 1
    fi
    remote=${BASH_REMATCH[1]}
  fi
done <<< "$output"
if [[ -z "$remote" ]]; then
  echo 'Staging failed: SSH returned no directory marker. Check the gcloud SSH session and retry.' >&2
  exit 1
fi
echo "Packaging PoC $commit..."
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
git -C "$root" -c core.autocrlf=false -c core.eol=lf archive --format=tar.gz --output="$work/poc.tgz" HEAD -- \
  src data/procedures.json deploy/poc deploy/gcloud/requirements.txt
echo "Uploading release..."
gcloud compute scp "${args[@]}" "$work/poc.tgz" "$name:$remote/poc.tgz"
echo "Installing release and verifying the viewer pages..."
gcloud compute ssh "$name" "${args[@]}" --command="set -e; cd '$remote'; tar -xzf poc.tgz deploy/poc/install.sh; sudo bash deploy/poc/install.sh '$remote/poc.tgz'; cd /; rm -rf '$remote'"
