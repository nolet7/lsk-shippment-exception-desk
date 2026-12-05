# Google Cloud legacy deployment

One Debian 12 Compute Engine VM runs the five LSK registers under systemd. SQLite lives on its persistent boot disk at /var/lib/lsk-legacy/registers.db. This preserves corrections across service restarts, VM stop/start and application redeployment. This single-node training deployment has no failover. It installs only the Operations application and its dependencies. No FDE service or model is deployed.

## Deploy from Google Cloud Shell

Use a billing-enabled sandbox project. The deployer needs permission to enable the Compute Engine and IAP APIs, create the VM, network and firewall rule, open an IAP tunnel and SSH with sudo. If your organization enforces OS Login, use an identity with OS Admin Login. The script grants no IAM roles. Allow outbound package downloads from Debian and PyPI. The VM uses an external IP for egress; the dedicated network permits inbound SSH from Google's IAP range and the portal listens on loopback.

    git clone --branch deploy/gcloud-legacy --single-branch https://github.com/nolet7/lsk-shippment-exception-desk.git
    cd lsk-shippment-exception-desk
    export PROJECT_ID=your-sandbox-project-id
    export ZONE=us-central1-a
    bash deploy/gcloud/deploy.sh

The script defaults to us-central1-a and an e2-small VM. Reserve the names lsk-legacy-net and lsk-legacy-iap-ssh for this deployment. The VM is named lsk-legacy. To redeploy, rerun the script in the same project and zone. A stopped VM must be started first. The installer retains the password, earlier releases and SQLite state. Its post-install check creates one fresh test shipment per run; an unsuccessful activation attempts to restore the previous release.

## Evidence on a successful run

| Seed | Original condition | Manual review |
|---|---|---|
| S-1042 | BOL 20,000 kg, scale net 19,760 kg; carrier invoice USD 880 against USD 800 rate | Check weight and carrier charge separately |
| S-1043 | Matched shipment and carrier charge | Clean control |
| S-1044 | Missing scale ticket, PO price different from contract | Request ticket and commercial review |

The smoke check authenticates, opens all five web apps, verifies the original fixture revisions and writes an isolated GCLOUD-TEST shipment across Sales, Dispatch, Scales, Freight and Accounting. It corrects gross weight to 35,000 kg, expects HTTP 409 on a stale edit, then checks all revision histories. The installer restarts the systemd service and reads the same test shipment again. Success prints its ID and “Verified five registers, write conflict, and persistence after service restart.” Original sample shipments stay available for the walkthrough.

## Open and inspect

From Cloud Shell, retrieve the generated lab password privately (the output is a credential):

    gcloud compute ssh lsk-legacy --project="$PROJECT_ID" --zone="$ZONE" --tunnel-through-iap --command="sudo cut -d= -f2 /etc/lsk-legacy.env"

From a terminal with gcloud, keep this tunnel running:

    gcloud compute ssh lsk-legacy --project="$PROJECT_ID" --zone="$ZONE" --tunnel-through-iap -- -N -L 127.0.0.1:8100:127.0.0.1:8100

Use http://localhost:8100 in a local browser, or use Cloud Shell Web Preview on port 8100 when tunneling from Cloud Shell. Sign in as **operator**. Inspect service logs with:

    gcloud compute ssh lsk-legacy --project="$PROJECT_ID" --zone="$ZONE" --tunnel-through-iap --command="sudo journalctl -u lsk-legacy -n 60 --no-pager"

## Costs and recovery

Stop the VM between exercises with **gcloud compute instances stop lsk-legacy --project="$PROJECT_ID" --zone="$ZONE"**. Disk charges continue while it is stopped. The boot disk is configured to be retained on VM deletion. Before deleting or replacing the VM, preserve the ledger using a backup or a stopped-VM disk snapshot, and record the disk name and zone. Recovery of a deleted VM requires reattaching the retained boot disk or restoring its snapshot. For final teardown, remove the VM, retained disk, unused firewall rule and dedicated network after confirming data disposition. No teardown is run by deployment.

Google references: [IAP TCP forwarding](https://cloud.google.com/iap/docs/using-tcp-forwarding) and [Compute Engine instance creation](https://cloud.google.com/sdk/gcloud/reference/compute/instances/create).
