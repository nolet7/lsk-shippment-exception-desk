# LSK Shipment Exception Desk

**Branch: `enterprise` · GKE enterprise staging with Vertex AI**

Runs the desk on GKE with signed IAP identity, per-site access, a Cloud SQL read model, shared review quotas and native Gemini tool calls. Source teams still record corrections and approvals in Operations. Follow the [enterprise deployment runbook](deploy/enterprise/README.md).

## Choose a branch

| Branch | What to use it for |
| --- | --- |
| [`main`](https://github.com/nolet7/lsk-shippment-exception-desk/tree/main) | Local training baseline |
| [`deploy/gcloud-legacy`](https://github.com/nolet7/lsk-shippment-exception-desk/tree/deploy/gcloud-legacy) | Legacy Operations on Compute Engine |
| [`poc`](https://github.com/nolet7/lsk-shippment-exception-desk/tree/poc) | Read-only FDE PoC beside Operations |
| [`pilot`](https://github.com/nolet7/lsk-shippment-exception-desk/tree/pilot) | Cloud Run pilot with Storage snapshots |
| [`enterprise`](https://github.com/nolet7/lsk-shippment-exception-desk/tree/enterprise) | GKE enterprise staging with Vertex AI |

A bulk sugar distributor needs two answers before cutoff. Can Finance bill the customer for the shipped quantity? Can it release the carrier invoice at the contracted rate? The CTO asked for a single-site, flat-rate-lane proof of concept that shows the evidence, the responsible person and a separate recommendation for each decision.

## Google Cloud pilot

This pilot runs the read-only FDE desk on Cloud Run using approved Operations snapshots. The existing apps remain the system of record. Start with the [pilot deployment and acceptance runbook](deploy/pilot/README.md). Its staged walkthrough follows the UnderCover example's progression from baseline operation to assisted review, human handoff and deployment verification.

## Live AI workflow

On the authenticated viewer (port 8110), open **Knowledge base** to inspect the eight versioned policy passages and **Agent observability** to inspect operational results. Run an investigation from the queue to populate the dashboard. On a shipment, use **Ask an agent** to select a review role and ask about billing, freight, weight, pricing, or cutoff risk. The conversation stays on the case page. Try **What evidence supports that?** after a shipment question. With a tool-capable OpenRouter model configured, the model requests read-only tools, receives the results, and orders the evidence for its answer. The reply shows the executed tool names and call IDs, the served model, and the final provider response ID. If the tool loop fails, the reply identifies the local fallback. Use only approved demo data because the interactive question and scoped results are sent to OpenRouter. The shared viewer role selector focuses answers for the demo. It does not grant identity-based access or authority to modify source records. [Staff engineering review and acceptance walkthrough](docs/architecture/agent-review.md).

## Start here

| Your goal | Open |
|---|---|
| Understand the deployed services, data flow and AI decision path | [Architecture and service inventory](docs/architecture/workflows.md) |
| Trace the mandate, role ownership, 13 modules and remaining acceptance work | [Coverage and delivery gates](docs/capstone/coverage.md) |
| Deploy on the existing GCP VM, configure OpenRouter or Gemini, or invite a viewer | [PoC operator guide](deploy/poc/README.md) |
| Run the five original business applications | [Legacy GCP runbook](deploy/gcloud/README.md) |
| Generate transactions, replay a shift and verify revisions | [Demo scenarios and traffic](demos/README.md) |
| Run the three FDE services independently with Docker Compose | [Local workshop](docs/local-workshop.md) |
| Prepare the presentations, exams and independent assignment | [Assessment](delivery/assessment.md) · [Field guide](docs/LSK_Shipment_Capstone_Field_Guide.pdf) |

The GCP viewer runs a **multi-agent investigation**. A coordinator dispatches billing and freight specialists concurrently. Each receives its own evidence and returns a checked handoff; Finance retains approval authority. [Agent workflow and concurrency limits](docs/architecture/workflows.md#concurrent-specialist-agents)

## Five-minute business demo

1. Open **DEMO-A-2001** in the legacy operator portal on port **8100**. In its original seed, dispatch declares 24,000 kg, the scale shows 23,750 kg net, and the carrier bills $1,025 against a $950 flat rate.
2. Open the same shipment in the read-only viewer on **8110**. Choose **Carrier payable first**. Show the $75 overage, the 250 kg shortfall, the rate card, ticket and procedure revisions.
3. After simulating confirmation from the Chief Scales Clerk, enter 40,000 kg gross and 16,000 kg tare in Weighbridge. Refresh and investigate again. Billing becomes ready for Finance review. The freight dispute remains open.
4. In Financial Operations, the reviewer records the two decisions and rationale. Compare that journal with the suggestions in the viewer. Reopening or refreshing the viewer alone never grants approval.


## Enterprise staging

For managed Gemini inference, named access, a multi-site Postgres read model and GKE deployment, see the [enterprise runbook](deploy/enterprise/README.md).

## Project structure and file responsibilities

Paths below are relative to this branch. Use the branch runbook above for deployment and access steps.

### Application and business records

| File | Responsibility |
| --- | --- |
| [`src/__init__.py`](src/__init__.py) | Declares the Python application package. |
| [`src/app.py`](src/app.py) | Defines FastAPI entry points for checks, cutoff risk and evidence lookup. Reads the versioned Operations packet when the local services run separately. Delegates calculations and retrieval to the shared pipeline packages. |
| [`src/ui.py`](src/ui.py) | Combines the three API results in the local Streamlit desk and detects mixed source revisions. |
| [`src/operations/__init__.py`](src/operations/__init__.py) | Declares the Operations package for the five departmental registers. |
| [`src/operations/web.py`](src/operations/web.py) | Serves the operator UI and APIs for Orders, Dispatch, Weighbridge, Freight Audit and Financial Operations, including the read-only source export. |
| [`src/operations/store.py`](src/operations/store.py) | Defines and validates register models and stores revision history in SQLite. Rejects stale edits and exports current upstream records. |
| [`src/operations/register.html`](src/operations/register.html) | Contains the HTML shell shared by the register pages. |
| [`src/operations/views.py`](src/operations/views.py) | Builds operator forms, summaries, validation messages and revision-history views. |
| [`src/operations/portal.css`](src/operations/portal.css) | Styles the operator and review interfaces. |
| [`src/operations/pilot_snapshot.py`](src/operations/pilot_snapshot.py) | Downloads a bounded, generation-pinned Cloud Storage snapshot and opens it read-only in SQLite. |
| [`src/showcase.py`](src/showcase.py) | Serves the authenticated review queue, case views, investigation, chat, knowledge base and observability. Selects the source backend by deployment configuration. |
| [`src/agent-chat.js`](src/agent-chat.js) | Posts questions and supported follow-ups without leaving the shipment page. |
| [`src/agent-status.js`](src/agent-status.js) | Updates per-agent activity while a shipment investigation runs. |

### Agent, ML and evidence pipeline

| File | Responsibility |
| --- | --- |
| [`src/agents/__init__.py`](src/agents/__init__.py) | Declares the investigation-agent package. |
| [`src/agents/coordinator.py`](src/agents/coordinator.py) | Admits and coordinates parallel Billing and Freight investigations on one shipment revision and combines the results. |
| [`src/agents/specialists.py`](src/agents/specialists.py) | Builds domain-scoped findings, retrieves the relevant policy passages and validates optional model plans. |
| [`src/agents/ask.py`](src/agents/ask.py) | Routes shipment questions by selected review role and topic, exposes read-only evidence tools and supplies local fallback answers. |
| [`src/guardrails/__init__.py`](src/guardrails/__init__.py) | Declares the model guardrails package. |
| [`src/guardrails/plan.py`](src/guardrails/plan.py) | Defines the plan schema and validates tool names, exception coverage, source references and policy citations. |
| [`src/llm/__init__.py`](src/llm/__init__.py) | Declares the model integration package. |
| [`src/llm/planner.py`](src/llm/planner.py) | Adapts provider responses to validated specialist plans and limits concurrent model calls. Supports cached batch plans. |
| [`src/llm/tool_chat.py`](src/llm/tool_chat.py) | Runs a bounded tool-call exchange, verifies each request and assembles answers from authorized tool results. |
| [`src/llm/vertex_runtime.py`](src/llm/vertex_runtime.py) | Uses Application Default Credentials for native Vertex AI Gemini requests and maps Gemini function calls and responses to the desk's tool loop. |
| [`src/ml/__init__.py`](src/ml/__init__.py) | Declares the ML scoring package. |
| [`src/ml/cutoff_risk.py`](src/ml/cutoff_risk.py) | Builds a synthetic logistic model, derives shipment features and scores cutoff risk. |
| [`src/observability/__init__.py`](src/observability/__init__.py) | Declares the operational telemetry package. |
| [`src/observability/agent_activity.py`](src/observability/agent_activity.py) | Tracks recent per-agent state in process memory for the case UI. |
| [`src/observability/telemetry.py`](src/observability/telemetry.py) | Records investigation and chat outcomes, policy references, timing and provider receipts using the configured deployment backend. |
| [`src/pipeline/__init__.py`](src/pipeline/__init__.py) | Declares the reconciliation pipeline package. |
| [`src/pipeline/checks.py`](src/pipeline/checks.py) | Applies deterministic ticket, weight, price and freight rules and produces separate billing and payable recommendations. |
| [`src/rag/__init__.py`](src/rag/__init__.py) | Declares the retrieval package. |
| [`src/rag/evidence.py`](src/rag/evidence.py) | Loads versioned procedures and matches evidence questions to shipment exceptions. |
| [`src/rag/retrieval.py`](src/rag/retrieval.py) | Ranks approved procedure passages within a specific domain and exception scope. |
| [`src/enterprise/__init__.py`](src/enterprise/__init__.py) | Declares the enterprise identity and data-access package. |
| [`src/enterprise/access.py`](src/enterprise/access.py) | Verifies IAP-signed JWTs against their issuer and configured audience and binds the named reviewer to the request. |
| [`src/enterprise/database.py`](src/enterprise/database.py) | Reads site-scoped shipment revisions and review events from PostgreSQL and enforces shared request quotas. |

### Build and deployment

| File | Responsibility |
| --- | --- |
| [`Dockerfile`](Dockerfile) | Builds the shared Python image for the local Compose services. |
| [`compose.yaml`](compose.yaml) | Defines the Operations and local FDE containers, ports, dependencies and SQLite volume. |
| [`requirements.txt`](requirements.txt) | Lists local Python application and workshop dependencies. |
| [`.github/workflows/check.yml`](.github/workflows/check.yml) | Runs the Python test suite, lint and the Operations browser checks, plus the PostgreSQL integration job. |
| [`.gitignore`](.gitignore) | Excludes generated files and developer-local artifacts from Git. |
| [`.gitattributes`](.gitattributes) | Defines repository line-ending rules for cross-platform deployment. |
| [`deploy/gcloud/README.md`](deploy/gcloud/README.md) | Explains legacy VM deployment, operator access and operations checks. |
| [`deploy/gcloud/deploy.sh`](deploy/gcloud/deploy.sh) | Provisions the legacy Compute Engine setup and uploads the release through IAP SSH. |
| [`deploy/gcloud/install.sh`](deploy/gcloud/install.sh) | Installs and switches the legacy release on the VM and runs readiness checks. |
| [`deploy/gcloud/lsk-legacy.service`](deploy/gcloud/lsk-legacy.service) | Defines the legacy Operations systemd service. |
| [`deploy/gcloud/requirements.txt`](deploy/gcloud/requirements.txt) | Lists Python dependencies for the legacy VM application. |
| [`deploy/gcloud/smoke.py`](deploy/gcloud/smoke.py) | Exercises the legacy HTTP register workflow and verification against a demo shipment. |
| [`deploy/poc/README.md`](deploy/poc/README.md) | Explains the read-only VM PoC rollout, local proxy access and model configuration. |
| [`deploy/poc/deploy.sh`](deploy/poc/deploy.sh) | Packages and uploads the FDE viewer release to the VM. |
| [`deploy/poc/install.sh`](deploy/poc/install.sh) | Installs the viewer release and verifies the queue, knowledge base and observability endpoints. |
| [`deploy/poc/configure-ai.sh`](deploy/poc/configure-ai.sh) | Prompts for a model and credential and configures the VM viewer's provider. |
| [`deploy/poc/lsk-poc.service`](deploy/poc/lsk-poc.service) | Defines the viewer's systemd service, read-only ledger access and separate telemetry state. |
| [`deploy/poc/requirements.txt`](deploy/poc/requirements.txt) | Lists the viewer's VM dependencies. |
| [`deploy/pilot/README.md`](deploy/pilot/README.md) | Explains Cloud Run setup, snapshot publication, service access and pilot acceptance. |
| [`deploy/pilot/Dockerfile`](deploy/pilot/Dockerfile) | Builds the non-root container for the Cloud Run viewer. |
| [`deploy/pilot/requirements.txt`](deploy/pilot/requirements.txt) | Lists Cloud Run runtime dependencies, including the Cloud Storage client. |
| [`deploy/pilot/deploy.sh`](deploy/pilot/deploy.sh) | Builds and deploys the pilot container to Cloud Run with private IAM access as the deployment default. |
| [`deploy/pilot/snapshot.py`](deploy/pilot/snapshot.py) | Builds a synthetic SQLite snapshot or exports approved training shipments from an existing ledger. |
| [`deploy/enterprise/README.md`](deploy/enterprise/README.md) | Explains GKE, Cloud SQL, workload identity, IAP, staging setup and acceptance gates. |
| [`deploy/enterprise/bootstrap.sh`](deploy/enterprise/bootstrap.sh) | Provisions or resumes GKE, Cloud SQL and Artifact Registry staging, binds workload identity and runs the database initialization job. |
| [`deploy/enterprise/bootstrap-job.yaml`](deploy/enterprise/bootstrap-job.yaml) | Runs the SQL bootstrap using a Cloud SQL Auth Proxy sidecar. |
| [`deploy/enterprise/bootstrap-roles.sql`](deploy/enterprise/bootstrap-roles.sql) | Creates separate runtime and ingest login roles if absent. |
| [`deploy/enterprise/service-account.yaml`](deploy/enterprise/service-account.yaml) | Maps the Kubernetes workload service account to the Google runtime identity for bootstrap. |
| [`deploy/enterprise/schema.sql`](deploy/enterprise/schema.sql) | Defines sites, reviewer scope, revision tables, the current-state view, review audit events and quota enforcement. |
| [`deploy/enterprise/seed_demo.py`](deploy/enterprise/seed_demo.py) | Emits idempotent SQL for the optional synthetic staging cohort and approved demo reviewer. |
| [`deploy/enterprise/import_ledger.py`](deploy/enterprise/import_ledger.py) | Validates and imports one site's approved SQLite export to PostgreSQL while preserving revisions. |
| [`deploy/enterprise/deploy.sh`](deploy/enterprise/deploy.sh) | Builds a commit-tagged enterprise image, applies the GKE workloads and waits for rollout. |
| [`deploy/enterprise/workload.yaml`](deploy/enterprise/workload.yaml) | Defines the service identity, desk deployment, database proxy, service, IAP backend configuration and horizontal autoscaler. |
| [`deploy/enterprise/ingress.yaml`](deploy/enterprise/ingress.yaml) | Defines external HTTPS routing for the configured hostname and certificate. |
| [`deploy/enterprise/Dockerfile`](deploy/enterprise/Dockerfile) | Builds the non-root GKE application container. |
| [`deploy/enterprise/requirements.txt`](deploy/enterprise/requirements.txt) | Lists PostgreSQL, Google authentication and application dependencies. |
| [`deploy/enterprise/python.sh`](deploy/enterprise/python.sh) | Selects a usable Python interpreter, including the Windows launcher. |
| [`deploy/enterprise/render.py`](deploy/enterprise/render.py) | Renders required environment placeholders in Kubernetes manifests. |

### Fixtures, demos and learning material

| File | Responsibility |
| --- | --- |
| [`data/registers.json`](data/registers.json) | Seeds synthetic sales, dispatch, scale, freight and accounting records. |
| [`data/procedures.json`](data/procedures.json) | Contains sample operating procedures used by evidence lookup and policy retrieval. |
| [`demos/README.md`](demos/README.md) | Documents training scenarios, expected outcomes and the traffic replay. |
| [`demos/load_shipments.py`](demos/load_shipments.py) | Loads and verifies repeatable demo shipment cohorts through Operations. |
| [`demos/traffic.py`](demos/traffic.py) | Simulates shipment traffic, corrections and journal activity at a configurable pace. |
| [`labs/demo.py`](labs/demo.py) | Runs a guided local walkthrough against sample shipments. |
| [`labs/track.py`](labs/track.py) | Records a model experiment through the optional MLflow workflow. |
| [`labs/retrieval/evaluate.py`](labs/retrieval/evaluate.py) | Evaluates the optional dense retrieval experiment separately from the desk runtime. |
| [`labs/retrieval/requirements.txt`](labs/retrieval/requirements.txt) | Lists dependencies for the retrieval experiment. |
| [`docs/LSK_Shipment_Capstone_Field_Guide.pdf`](docs/LSK_Shipment_Capstone_Field_Guide.pdf) | Contains the capstone plan, exercises and pilot expectations. |
| [`docs/architecture/agent-review.md`](docs/architecture/agent-review.md) | Documents the AI workflow, component boundaries, guardrails and operational limits. |
| [`docs/architecture/workflows.md`](docs/architecture/workflows.md) | Maps application and deployment workflows and service responsibilities. |
| [`docs/capstone/coverage.md`](docs/capstone/coverage.md) | Tracks delivery stages, role ownership and curriculum coverage. |
| [`docs/local-workshop.md`](docs/local-workshop.md) | Provides the local setup and walkthrough for the separate FDE services. |
| [`delivery/assessment.md`](delivery/assessment.md) | Contains training assessments, interview prompts and delivery playbooks. |

### Tests

| File | Responsibility |
| --- | --- |
| [`tests/test_operations.py`](tests/test_operations.py) | Tests register validation, record revisions and Operations API behavior. |
| [`tests/test_workflow.py`](tests/test_workflow.py) | Tests the local reconciliation, risk and evidence service contracts. |
| [`tests/test_legacy_restart.py`](tests/test_legacy_restart.py) | Checks persisted Operations behavior across a restart. |
| [`tests/browser/portal.py`](tests/browser/portal.py) | Exercises the operator portal in a browser. |
| [`tests/test_showcase.py`](tests/test_showcase.py) | Tests the FDE viewer, case evidence, agent chat, revision checks and observability. |
| [`tests/test_capstone_acceptance.py`](tests/test_capstone_acceptance.py) | Checks expected billing and payable outcomes across the published demo cases. |
| [`tests/test_pilot_snapshot.py`](tests/test_pilot_snapshot.py) | Checks that the pilot can use published snapshot bytes in read-only mode. |
| [`tests/test_enterprise.py`](tests/test_enterprise.py) | Exercises enterprise identity and site access, quota responses and Gemini tool-call translation. |
| [`tests/enterprise_postgres.py`](tests/enterprise_postgres.py) | Exercises the real PostgreSQL schema, scoped reads, revision imports, shared quotas and audit access. |

## Curriculum completion branches

The [data integration lab](docs/curriculum/data.md) adds correction replay, a transactional inbox and outbox, quarantine, and optional Pub/Sub and Firestore integration.

The [ML, NLP and retrieval labs](docs/curriculum/evaluation.md) add a held-out cutoff benchmark, model artifact, clustering, backlog simulation, note analysis and vector store comparisons.

The [agent and UI labs](docs/curriculum/agents.md) compare direct, LangChain and LlamaIndex adapters, test scoped memory and prompt variants, and provide a Gradio streamed progress interface.

The [solo freight accrual capstone](capstone/accrual/README.md) contains an independent preview service, labeled month-end fixtures, automated tests, a demo talk track and an assessment rubric.

The [curriculum acceptance matrix](docs/curriculum/acceptance.md) identifies reproducible evidence, stakeholder discovery tasks, and live rollout gates.
