# LSK enterprise staging on GKE and Vertex AI

The existing Operations apps retain ownership of shipment records and Finance approvals. This release adds a separate enterprise desk with managed inference and a shared operational read model. The public pilot stays independently deployable.

```mermaid
flowchart TD
  I["Operations systems"] --> J["Validated revision import"]
  J --> D["Cloud SQL PostgreSQL"]
  U["Named reviewer"] --> A["IAP and HTTPS load balancer"]
  A --> G["GKE Autopilot shipment desk"]
  G --> D
  G --> V["Vertex AI Gemini · function calling"]
  V --> G
```

| Layer | Implementation |
|---|---|
| Managed models | Vertex AI Gemini handles live function calls and optional specialist planning. The desk executes the role-scoped, read-only tools and validates the result. Google credentials come from GKE Workload Identity. |
| Runtime | GKE Autopilot Deployment, two to six replicas, Cloud SQL Auth Proxy sidecar, Artifact Registry and Cloud Build. |
| Data | Cloud SQL PostgreSQL with separate runtime and ingest roles. The validated importer preserves revisions, rejects a shipment ID owned by another site and rejects changed data masquerading as an existing revision. |
| Access | IAP identity with signed JWT and exact audience verification. The stable IAP subject maps to sites in PostgreSQL. Each dashboard and shipment read applies that scope. The existing role dropdown focuses questions within an assigned site. It is not departmental RBAC. |
| Operations | Shared per-user and global review admission across pods. PostgreSQL stores scoped investigation outcomes, citations, tool receipts and fallback reasons. The quota limits review attempts, rather than tokens or spend. |

## Stage in a separate Google Cloud project or approved namespace

1. Provision a GKE Autopilot cluster, Cloud SQL for PostgreSQL, an Artifact Registry Docker repository and HTTPS DNS/certificate for the desk. Enable Vertex AI, IAP, GKE, Cloud SQL Admin and Cloud Build APIs. Use an approved project and workload egress policy.
2. Create separate `lsk_runtime` and `lsk_ingest` SQL login roles and apply [schema.sql](schema.sql) as database owner. Put the runtime DSN using `host=127.0.0.1 port=5432` and a randomly generated signing value into Kubernetes Secret `lsk-runtime` keys `dsn` and `signing` in namespace `lsk-enterprise`. Enforce your cluster secret and rotation policy. Give the runtime Google service account Vertex AI User and Cloud SQL Client. Bind the namespace's `shipment-desk` Kubernetes service account to that Google account using Workload Identity Federation.
3. Insert a site and map approved users' stable IAP `sub` claims to it in `reviewer_sites`. Import a validated export over an authorized Cloud SQL connection with `LSK_INGEST_DSN` configured:
   ```bash
   python -m pip install -r deploy/enterprise/requirements.txt
   python -m deploy.enterprise.import_ledger --site north --source /path/to/approved.db
   ```
4. Set `PROJECT_ID`, `GKE_CLUSTER`, `GKE_LOCATION`, `CLOUD_SQL_INSTANCE`, `ENTERPRISE_IMAGE_REPO`, `ENTERPRISE_RUNTIME_SA` and `IAP_AUDIENCE`. Run `bash deploy/enterprise/deploy.sh`. Set `VERTEX_MODEL` to an active, tool-capable Gemini model approved for the selected `VERTEX_LOCATION` (default `us-central1`). Validate the model against the [current regional catalog](https://cloud.google.com/vertex-ai/generative-ai/docs/learn/locations).
5. For a new IAP backend, use a placeholder audience for the initial rollout so business requests fail closed. Set `TLS_CERT_NAME` to your pre-shared certificate name and `DESK_HOSTNAME` to your hostname. Render and apply [ingress.yaml](ingress.yaml) with `envsubst '$TLS_CERT_NAME $DESK_HOSTNAME' < deploy/enterprise/ingress.yaml | kubectl -n lsk-enterprise apply -f -`. When the load balancer is ready, point DNS to it, grant reviewer identities IAP access, copy the exact signed JWT audience from the IAP backend, and rerun the deployment with that value. If your GKE version or organization requires a custom IAP OAuth client, configure it on the BackendConfig before onboarding. `/healthz` returns process liveness only and exposes no shipment or dependency data.

## Acceptance gates

- Sign in as reviewers from two sites. Confirm a permitted case loads and guessing another site's ID returns 404. Confirm an unsigned or wrongly scoped identity cannot load case data.
- Import the same export twice, then import a verified new revision. Confirm one revision per source record and the corrected decision in the desk.
- On an open exception, verify **Live Vertex AI agent · tools executed**, the model version, provider response ID and cited policy. Exercise a model outage and confirm the visible local fallback and audit entry.
- Run a staged concurrent review replay. Confirm shared quotas across pods, check database connections, p95 latency, fallback rate, quota saturation and provider spend. Rehearse database restoration and application rollback. Archive audit records and expire quota buckets under the organization's retention schedule before launch.

This branch is a staging release. Source ingestion uses an explicit export job, named users in a database ACL and direct Vertex Gemini inference. A managed Agent Engine runtime, automatic source CDC, formal SSO group sync and live organization-scale capacity validation remain separate rollout work.

## Bootstrap a clean staging project

Run the following in Google Cloud Shell with the approved project selected. This creates a **billable** GKE Autopilot cluster and zonal Cloud SQL staging instance, a Docker repository, the workload identity bindings and the database roles/schema. It keeps the SQL bootstrap credentials in a namespace-scoped Kubernetes Secret. The bootstrap needs a project administrator or equivalent delegated permissions. A zonal database is the staging default. Regional HA, backup/restore validation and capacity sizing belong in the production change.

```bash
export PROJECT_ID=ai-platform-lab-509800 REGION=us-central1
export LSK_SEED_DEMO=1
bash deploy/enterprise/bootstrap.sh
```

Use a separate approved project ID if your organization supplies one. The bootstrap prints the deployment settings to export. Set an approved tool-capable `VERTEX_MODEL` in `VERTEX_LOCATION`. For the first rollout, set `IAP_AUDIENCE=pending` and run `bash deploy/enterprise/deploy.sh`. The placeholder fails closed on user traffic. If Cloud Build reports registry permissions, give its build identity Artifact Registry Writer on the new repository using your team's approved build IAM setup.

Configure the company's HTTPS hostname, pre-shared TLS certificate and IAP backend as described above. Then deploy again with the backend's exact signed audience. After your initial IAP sign-in, open `https://YOUR_HOSTNAME/whoami` to get your own stable subject. To assign yourself to just the synthetic cohort from an authorized admin shell:

```bash
export LSK_SEED_DEMO=1
read -r -p 'Verified IAP subject: ' DEMO_REVIEWER_SUBJECT
export DEMO_REVIEWER_SUBJECT
bash deploy/enterprise/bootstrap.sh
```

The seeded cohort includes **S-1042**. After sign-in, ask why carrier payable is on hold. Confirm the **$80 variance**, cited policy and live Vertex AI tool receipt. Use a second account without the site assignment to confirm it cannot load that case. The pilot app and Operations apps are separate from this rollout.

For failed database migration, find the `lsk-db-init-*` Job and inspect the `migrate` container logs. The startup job uses GKE native sidecars for the database proxy, so use a current Autopilot release supporting restartable init containers. Keep the bootstrap Secret until credentials are rotated or released to the approved enterprise secret workflow.
