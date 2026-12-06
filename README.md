# LSK Shipment Exception Desk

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

## Repository map

| Directory | Responsibility |
|---|---|
| `src/operations/` | Five departmental applications, validation and durable SQLite revisions |
| [`src/agents/`](src/agents) | Coordinator and concurrent billing and freight specialists |
| [`src/rag/`](src/rag) | Live scoped passage retrieval and standalone procedure lookup |
| [`src/ml/`](src/ml) | Synthetic cutoff-risk model, features and scoring |
| [`src/llm/`](src/llm) | OpenRouter and Vertex planning adapters, provider limits and plan caching |
| [`src/guardrails/`](src/guardrails) | Plan schema, tool allowlist and citation verification |
| [`src/observability/`](src/observability) | Per-case live activity and persistent dashboard metrics |
| [`src/pipeline/`](src/pipeline) | Shared deterministic financial reconciliation |
| `src/showcase.py` | Authenticated GCP queue, case comparison and investigation handoff |
| `src/app.py`, `src/ui.py` | Three workshop API entry points and Streamlit client |
| `data/`, `demos/`, `labs/` | Reference procedures, synthetic scenarios, traffic and learning exercises |
| `deploy/gcloud/`, `deploy/poc/` | Legacy and viewer release, verification and access |
| `tests/`, `tests/browser/` | Workflow, API, persistence and browser regression checks |
| `docs/architecture/`, `docs/capstone/`, `delivery/` | Design, evidence, ownership and assessment |

## Enterprise staging

For managed Gemini inference, named access, a multi-site Postgres read model and GKE deployment, see the [enterprise runbook](deploy/enterprise/README.md).
