# LSK Shipment Exception Desk

**PoC branch:** [Deploy the FDE showcase, run the CTO demonstration and invite a read-only reviewer](deploy/poc/README.md). The legacy deployment and operator workflow continue on port 8100.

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
