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
