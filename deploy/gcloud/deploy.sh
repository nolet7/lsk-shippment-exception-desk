#!/usr/bin/env bash
# Launch from a checked-out branch in Cloud Shell or Bash with gcloud installed.
set -euo pipefail
: "${PROJECT_ID:?Set PROJECT_ID to the billing-enabled sandbox project}"
zone=${ZONE:-us-central1-a}
name=${LSK_INSTANCE:-lsk-legacy}
network=${name}-net
firewall=${name}-iap-ssh
[[ "$name" =~ ^lsk-(legacy|pilot)$ ]] || { echo 'Unsupported instance name' >&2; exit 1; }
root=$(cd "$(dirname "$0")/../.." && pwd)
gc=(gcloud --quiet --project="$PROJECT_ID")
"${gc[@]}" services enable compute.googleapis.com iap.googleapis.com
if ! "${gc[@]}" compute networks describe "$network" >/dev/null 2>&1; then
  "${gc[@]}" compute networks create "$network" --subnet-mode=auto
fi
if ! "${gc[@]}" compute firewall-rules describe "$firewall" >/dev/null 2>&1; then
  "${gc[@]}" compute firewall-rules create "$firewall" --network="$network" \
    --allow=tcp:22 --source-ranges=35.235.240.0/20 --target-tags="$firewall"
fi
if ! "${gc[@]}" compute instances describe "$name" --zone="$zone" >/dev/null 2>&1; then
  "${gc[@]}" compute instances create "$name" --zone="$zone" --machine-type=e2-small \
    --network="$network" --tags="$firewall" --labels="application=$name,purpose=training" \
    --image-family=debian-12 --image-project=debian-cloud --boot-disk-size=12GB \
    --boot-disk-type=pd-balanced --no-boot-disk-auto-delete --no-service-account --no-scopes
fi
label=$("${gc[@]}" compute instances describe "$name" --zone="$zone" --format='value(labels.application)')
[[ "${label%$'\r'}" == "$name" ]] || { echo "Instance is not labeled for this application" >&2; exit 1; }
ssh_vm() { "${gc[@]}" compute ssh "$name" --zone="$zone" --tunnel-through-iap --command="$1"; }
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
# Archive committed Git blobs so Windows checkout filters cannot alter Linux scripts.
git -C "$root" -c core.autocrlf=false -c core.eol=lf archive --format=tar.gz --output="$work/release.tgz" HEAD -- \
  src/__init__.py src/operations data/registers.json deploy/gcloud
remote=''
for attempt in {1..24}; do
  if output=$(ssh_vm 'dir=$(mktemp -d /tmp/lsk-upload.XXXXXXXX) && echo "LSK_STAGE=$dir"'); then
    while IFS= read -r line; do
      line=${line%$'\r'}
      if [[ "$line" =~ ^LSK_STAGE=(/tmp/lsk-upload\.[a-zA-Z0-9]{8})$ ]]; then
        remote=${BASH_REMATCH[1]}
      fi
    done <<< "$output"
    [[ -z "$remote" ]] || break
  fi
  sleep 5
done
[[ "$remote" =~ ^/tmp/lsk-upload\.[a-zA-Z0-9]+$ ]] || { echo "IAP SSH did not become ready" >&2; exit 1; }
"${gc[@]}" compute scp --zone="$zone" --tunnel-through-iap "$work/release.tgz" "$name:$remote/release.tgz"
ssh_vm "set -e; cd '$remote'; tar -xzf release.tgz deploy/gcloud/install.sh; sudo bash deploy/gcloud/install.sh '$remote/release.tgz'; cd /; rm -rf '$remote'"
