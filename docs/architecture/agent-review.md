# Staff engineering review

## Findings and implementation

The original viewer scored cutoff risk with a synthetic model, then gave agents procedures by direct code lookup. The FAISS experiment ran separately. Activity labels captured state but did not measure whether the work helped a reviewer. The deployed path now uses retrieval inside both specialists and records outcomes in a separate operational database.

```mermaid
flowchart TD
 A["Allowlisted case and signed revision"] --> B["Reconcile the four source registers"]
 B --> M["Logistic regression: cutoff probability"]
 M --> C["Coordinator dispatches two agents"]
 C --> D["Billing: ticket, weight, price"]
 C --> E["Freight: carrier rate"]
 D --> K["Retrieve procedure passages within agent and exception scope"]
 E --> K
 K --> L["Optional LLM: order steps and select supporting passages"]
 L --> G["Validate schema, tools, records, procedure and passage IDs"]
 K --> F["Local evidence and manual review path"]
 G --> H["Recheck revision and present handoff"]
 F --> H
 H --> O["Separate telemetry database and viewer dashboard"]
 H --> J["Finance records its own decision"]
```

**ML.** The same probability from the queue model is passed to the specialists as triage context. The queue ranks by urgency. Deterministic rules establish holds. The model was trained on synthetic cases; calibration on actual operations remains a pilot gate.

**Agentic RAG and LLM.** Each specialist queries an approved, versioned passage index with the observed discrepancy, applicable procedure and chosen focus. TF-IDF ranks passages after filtering by domain and exception. The optional OpenRouter or Vertex planner can select and cite an eligible passage per step. Unsupported tools, cross-scope citations, missing steps and extra schema fields trigger local review. A successful remote plan may be served from cache. This is bounded, lexical RAG; the separate dense retrieval lab remains optional.

**Trust boundaries.** The VM viewer authenticates requests, checks the shipment allowlist, reads the ledger in read-only mode, checks the signed source revision and limits admission and model concurrency. Its model tools are fixed read-only operations. The release-managed knowledge corpus has no viewer upload path. Unstructured source identifiers suppress external planning for the affected agent. Source IDs that pass format validation are still sent to the selected provider, so enable it only for approved demo data. Shared training credentials and a single site remain limitations. For a production pilot require named identities, role/site-specific policy, egress review and an independent access audit.

**Effectiveness.** The dashboard aggregates up to 1,000 recent permitted delivered or rejected attempts from a capped 10,000-event SQLite store on the VM. It shows per-agent latency, warning counts, citation coverage and agreement with an already recorded Finance decision. Repeated reviews count separately. A cached plan counts as a review. Agreement is observational and an incomplete proxy for correctness. Independent labels, provider cost/usage, quality by cohort and matched manual-review times are still required to establish business effectiveness. Unexpected server crashes and auth denials require service/access logs; the dashboard is not a comprehensive security audit.

## Follow the code

Start in [the viewer](../../src/showcase.py). Its investigation endpoint calls [the coordinator](../../src/agents/coordinator.py), which reconciles the shipment and attaches the [ML cutoff score](../../src/ml/cutoff_risk.py). [Billing and freight specialists](../../src/agents/specialists.py) call [the passage retriever](../../src/rag/retrieval.py) over [versioned procedures](../../data/procedures.json). [The LLM adapter](../../src/llm/planner.py) submits a scoped plan and applies [the plan guardrails](../../src/guardrails/plan.py). After a revision recheck, the viewer records the outcome in [the telemetry store](../../src/observability/telemetry.py).

## Demonstrate the integration

1. Visit `/knowledge` as viewer. Find the freight procedure and its two passage IDs.
2. Open a permitted case with an outstanding freight discrepancy, select **Carrier payable first**, and inspect the shortfall/overage, risk, agent, planner mode and exact passage cited.
3. Refresh `/observability`. Locate the run and inspect Freight agent latency, citation coverage and any fallback. A 0/0 agreement denominator means Finance has not yet recorded a comparable disposition.
4. Use the operator portal to correct the disputed source and rerun. Confirm the financial recommendation changes independently of Finance's journal. To test rejection of unauthorized tools or invented citations, run the automated test suite using the local workshop instructions.
