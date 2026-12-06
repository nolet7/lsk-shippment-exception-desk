# LSK Shipment Exception Desk

**Branch: `deploy/gcloud-legacy` · Legacy Operations on Compute Engine**

Deploys the five editable Operations registers as the system of record on port 8100. The local FDE services remain available for workshop exercises. Follow the [legacy VM runbook](deploy/gcloud/README.md).

## Choose a branch

| Branch | What to use it for |
| --- | --- |
| [`main`](https://github.com/nolet7/lsk-shippment-exception-desk/tree/main) | Local training baseline |
| [`deploy/gcloud-legacy`](https://github.com/nolet7/lsk-shippment-exception-desk/tree/deploy/gcloud-legacy) | Legacy Operations on Compute Engine |
| [`poc`](https://github.com/nolet7/lsk-shippment-exception-desk/tree/poc) | Read-only FDE PoC beside Operations |
| [`pilot`](https://github.com/nolet7/lsk-shippment-exception-desk/tree/pilot) | Cloud Run pilot with Storage snapshots |
| [`enterprise`](https://github.com/nolet7/lsk-shippment-exception-desk/tree/enterprise) | GKE enterprise staging with Vertex AI |

LSK is a fictional bulk sugar distributor. Its staff already have software to enter customer orders, issue bills of lading, record scale readings, check carrier invoices and keep a manual accounting journal. A shipment ID connects the departments. A clerk still has to open four registers, compare their records and decide whether to hold customer billing, the carrier payable, or both.

**CTO mandate.** Give reviewers one evidence-backed view of a shipment and a prioritized exception queue workflow. Keep departmental staff responsible for corrections and Finance responsible for financial decisions. Start on one site and one flat-rate lane. The runnable desk scores individual shipments; portfolio-wide queue sorting is a pilot task.

## Deploy the legacy registers to Google Cloud

This branch packages the five departmental registers for a single Compute Engine VM with a persistent SQLite ledger. The deployment runs a seeded HTTP smoke test, restarts the service, and verifies the same records again. Follow the [Google Cloud deployment and verification guide](deploy/gcloud/README.md).

## 1. Run the business before the FDE arrives

From the repository root in PowerShell, with Docker Compose available:

    $env:OPERATIONS_PASSWORD = "local-training-pass"
    $env:DEMO_API_KEY = "local-training-reader"
    docker compose up --build -d

Open http://localhost:8100. Sign in as **operator** using OPERATIONS_PASSWORD. Bash users use export NAME=value. The baseline only starts LSK Operations. No CRM account, SaaS integration, model provider or cloud credential is required. Both passwords here are local examples.

| Application in LSK Operations | Owner | Work performed before the FDE |
|---|---|---|
| LSK Order Management | Sales & Planning Coordinator | Enter a PO, ordered kilograms, contract and order prices in USD per metric tonne, and hours to cutoff. |
| LSK Dispatch Management | Senior Operations Coordinator | Record the BOL ID and declared load weight. |
| LSK Weighbridge Management | Chief Scales Clerk | Enter or correct gross, tare and ticket ID. |
| LSK Freight Audit | Freight Sourcing Analyst | Maintain the applicable flat rate and billed carrier amount for each shipment. |
| LSK Financial Operations | Financial Accounting Coordinator | Compare source records manually, enter separate billing and payable dispositions and document why. |

The departments have separate browser forms and revision histories in a single local application. Each form can create a record for a new shipment ID or revise an existing one. A stale write returns 409. SQLite persists revisions in the Compose volume. The shared operator login is a single-site training convenience. The guide covers named identities and role-based isolation for the pilot.

**Manual exercise.** Open S-1042 in each register. Reconcile 34,760 kg gross less 15,000 kg tare against the 20,000 kg BOL. Compare FI-92 ($880) with RC-8 ($800). Enter two holds and both discrepancies in the Accounting journal. Time the exercise and count the screens used.

## 2. Bring in the FDE

With the same environment variables and volume, run:

    docker compose --profile fde up --build -d

Open http://localhost:8501. Review S-1042 and ask “Which carrier invoice and lane rate should I verify?” Compare the desk output with the human journal. The desk reads an authenticated export of the current source records. Its reader key cannot change departmental records. The journal is excluded from the export.

| FDE service | Local port | Function |
|---|---:|---|
| Checks API | 8101 | Compute the weight/price/freight discrepancies and independent billing and payable dispositions. |
| Cutoff risk API | 8102 | Score review urgency with a synthetic logistic regression model. |
| Evidence API | 8103 | Match questions to open exceptions and cite the source procedure and transaction IDs. |
| Streamlit desk | 8501 | Combine the three responses and detect source revisions changing between requests. |

**Correction exercise.** In Weighbridge tickets change gross to 35,000 kg. Save a revision and refresh the desk. Net now matches the BOL, so billing is eligible for review; the $80 carrier discrepancy stays open. The journal retains the operator's earlier decision until Finance updates it. Record what changed and the human reviewer’s reason. Try a new shipment with only a sales record to see the desk report the missing registers. Source downtime returns an error instead of a fixture-based clearance.

## 3. Develop and test without Docker

Use Python 3.11 or later. Activate a virtual environment and run:

    python -m pip install -r requirements.txt
    python -m unittest discover -s tests -v
    python -m labs.demo

For the live walkthrough set the same two credentials in every terminal. Start the baseline with **python -m uvicorn src.operations.web:app --port 8100**. For the FDE API processes set **OPERATIONS_URL=http://localhost:8100**. In separate shells start **python -m uvicorn src.app:rules --port 8101**, **python -m uvicorn src.app:risk --port 8102**, **python -m uvicorn src.app:assistant --port 8103** and **streamlit run src/ui.py**. The APIs expose /docs. When OPERATIONS_URL is unset, the offline exercise reads the same local SQLite register schema in-process. Set DB_PATH to choose a fresh exercise database.

## Capstone deliverables

Read [the LSK field guide](docs/LSK_Shipment_Capstone_Field_Guide.pdf) for the 13-module plan, engineering review, inputs, pilot gates and solo freight-accrual assignment. [Delivery and assessment](delivery/assessment.md) contains five playbooks, two exams and interview questions. The first deployment is a synthetic training exercise. Month-end replay, fine-grained identities, field-level access, cloud rollout and dense/generative retrieval are extension work. The rules assume one sales line and a flat freight rate. Validate tolerances and contract terms before expanding the scope.

Stop the demo with **docker compose --profile fde down**. The named volume retains entered records.

## Populate the five applications with practice shipments

Use the [demo data loader and scenario answer key](demos/README.md) to create seven synthetic shipments through the deployed portal, verify all 35 departmental records, and rehearse a correction without overwriting earlier exercises.

For paced activity across the five departments, see [traffic generation, replay and database inspection](demos/README.md#generate-ongoing-operations-traffic).

## Project structure and file responsibilities

Paths below are relative to this branch. Use the branch runbook above for deployment and access steps.

### Application and business records

| File | Responsibility |
| --- | --- |
| [`src/__init__.py`](src/__init__.py) | Declares the Python application package. |
| [`src/app.py`](src/app.py) | Defines FastAPI entry points for checks, cutoff risk and evidence lookup. Reads the versioned Operations packet when the local services run separately. Contains the reconciliation, risk scoring and evidence logic in this baseline. |
| [`src/ui.py`](src/ui.py) | Combines the three API results in the local Streamlit desk and detects mixed source revisions. |
| [`src/operations/__init__.py`](src/operations/__init__.py) | Declares the Operations package for the five departmental registers. |
| [`src/operations/web.py`](src/operations/web.py) | Serves the operator UI and APIs for Orders, Dispatch, Weighbridge, Freight Audit and Financial Operations, including the read-only source export. |
| [`src/operations/store.py`](src/operations/store.py) | Defines and validates register models and stores revision history in SQLite. Rejects stale edits and exports current upstream records. |
| [`src/operations/register.html`](src/operations/register.html) | Contains the HTML shell shared by the register pages. |
| [`src/operations/views.py`](src/operations/views.py) | Builds operator forms, summaries, validation messages and revision-history views. |
| [`src/operations/portal.css`](src/operations/portal.css) | Styles the operator and review interfaces. |

### Build and deployment

| File | Responsibility |
| --- | --- |
| [`Dockerfile`](Dockerfile) | Builds the shared Python image for the local Compose services. |
| [`compose.yaml`](compose.yaml) | Defines the Operations and local FDE containers, ports, dependencies and SQLite volume. |
| [`requirements.txt`](requirements.txt) | Lists local Python application and workshop dependencies. |
| [`.github/workflows/check.yml`](.github/workflows/check.yml) | Runs the Python test suite, lint and the Operations browser checks. |
| [`.gitignore`](.gitignore) | Excludes generated files and developer-local artifacts from Git. |
| [`.gitattributes`](.gitattributes) | Defines repository line-ending rules for cross-platform deployment. |
| [`deploy/gcloud/README.md`](deploy/gcloud/README.md) | Explains legacy VM deployment, operator access and operations checks. |
| [`deploy/gcloud/deploy.sh`](deploy/gcloud/deploy.sh) | Provisions the legacy Compute Engine setup and uploads the release through IAP SSH. |
| [`deploy/gcloud/install.sh`](deploy/gcloud/install.sh) | Installs and switches the legacy release on the VM and runs readiness checks. |
| [`deploy/gcloud/lsk-legacy.service`](deploy/gcloud/lsk-legacy.service) | Defines the legacy Operations systemd service. |
| [`deploy/gcloud/requirements.txt`](deploy/gcloud/requirements.txt) | Lists Python dependencies for the legacy VM application. |
| [`deploy/gcloud/smoke.py`](deploy/gcloud/smoke.py) | Exercises the legacy HTTP register workflow and verification against a demo shipment. |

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
| [`docs/LSK_Shipment_Capstone_Field_Guide.pdf`](docs/LSK_Shipment_Capstone_Field_Guide.pdf) | Contains the capstone plan, exercises and pilot expectations. |
| [`delivery/assessment.md`](delivery/assessment.md) | Contains training assessments, interview prompts and delivery playbooks. |

### Tests

| File | Responsibility |
| --- | --- |
| [`tests/test_operations.py`](tests/test_operations.py) | Tests register validation, record revisions and Operations API behavior. |
| [`tests/test_workflow.py`](tests/test_workflow.py) | Tests the local reconciliation, risk and evidence service contracts. |
| [`tests/test_legacy_restart.py`](tests/test_legacy_restart.py) | Checks persisted Operations behavior across a restart. |
| [`tests/browser/portal.py`](tests/browser/portal.py) | Exercises the operator portal in a browser. |
