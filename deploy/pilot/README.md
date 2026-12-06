# LSK Cloud Run pilot

The FDE desk runs on a private Cloud Run service. Sales, Dispatch, Weighbridge, Freight Audit and Financial Operations continue to own their records and decisions. Cloud Run reads a published, allowlisted Operations snapshot from Cloud Storage. Publishing a newer snapshot is a separate operator step. There is no VM in this deployment path.

| Stage | Acceptance evidence |
|---|---|
| Baseline | Time a manual case review in the existing Operations apps. Record the source revisions. |
| Assisted review | Confirm the FDE shows the same source revisions, independent billing and freight recommendations, and cited evidence. |
| Human handoff | In Operations, record a decision or source correction. Publish a new approved snapshot and confirm the desk shows the updated revision. |
| Pilot review | Check Cloud Logging for live tool activity and fallback events. Compare manual and assisted timing before asking Finance to expand. |

## Prepare Google Cloud

Use a billing-enabled sandbox project and enable Cloud Run, Cloud Build, Artifact Registry, Cloud Storage and Secret Manager. Prepare a private bucket, a dedicated Cloud Run runtime service account, and a Secret Manager secret containing a random signing value. Grant that service account Storage Object Viewer on the snapshot bucket and Secret Manager Secret Accessor on the signing secret. Grant named reviewers Cloud Run Invoker on the deployed service. The Windows user may use the local service proxy from WSL.

Use only approved training records. To build a fresh example snapshot, install the root Python requirements and run:

```bash
python -m deploy.pilot.snapshot --output /tmp/lsk-pilot-seed.db
gcloud storage cp /tmp/lsk-pilot-seed.db gs://YOUR_PRIVATE_BUCKET/pilot.db
```

To publish current approved demo revisions, pass `--source /path/to/approved-ledger-copy.db` and a fresh output path. The exporter copies only the configured training IDs and preserves their revision history. Upload to the same object to refresh the pilot. Dates, notes and record contents within those training IDs are included, so review the source first.

## Deploy and verify

```bash
export PROJECT_ID=ai-platform-lab-509800 REGION=us-central1
export SNAPSHOT_URI=gs://YOUR_PRIVATE_BUCKET/pilot.db
export PILOT_SERVICE_ACCOUNT=lsk-pilot@YOUR_PROJECT.iam.gserviceaccount.com
export PILOT_SIGNING_SECRET=lsk-pilot-signing
bash deploy/pilot/deploy.sh
gcloud run services proxy lsk-pilot-desk --project="$PROJECT_ID" --region="$REGION" --port=8210
```

Cloud Run IAM authenticates the viewer. Keep the Invoker IAM check enabled and the service private. The secret signs revision-bound actions. For OpenRouter tool calling, grant the runtime account access to a separate key secret and set `OPENROUTER_SECRET` and optionally `OPENROUTER_MODEL` before deploying.

Open [the FDE desk](http://127.0.0.1:8210/) while the proxy is open. The built-in seed includes S-1042. Ask why carrier payable is on hold and check the cited invoice, rate card and procedure. Open `/observability` after asking. The dashboard's local cache resets on instance replacement. Use the Cloud Logging filter `resource.type="cloud_run_revision" resource.labels.service_name="lsk-pilot-desk" jsonPayload.event="pilot_review"` for the durable operational events, subject to the project's log retention settings.

The pilot limits scaling to one instance. Cloud Run, builds, storage and external model calls may incur charges. Continue to use the existing Operations portal for editing and Finance decisions.
