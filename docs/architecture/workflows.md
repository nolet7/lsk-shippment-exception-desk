# Architecture and service inventory

For the live ML → scoped retrieval → model → guardrail → telemetry sequence and the pilot limits, see [the staff engineering review](agent-review.md).

## Google Cloud showcase

```mermaid
flowchart TD
  O["Department operator"] --> T["IAP and SSH local forward"]
  R["Read-only reviewer"] --> I["IAP viewer tunnel"]
  T --> L["Legacy FastAPI service · 8100"]
  I --> V["PoC FastAPI service · 8110"]
  L -->|Append revisions| D[("SQLite on VM disk")]
  D -->|Read-only snapshot| V
  V --> P["Shared Python pipeline"]
  P -->|Optional HTTPS| M["OpenRouter or Vertex AI"]
  M -->|Structured plan| V
  V --> H["Evidence and proposed decisions"]
  H --> F["Finance reviewer"]
  F -->|Operator journal| L
```

Both systemd processes run on the same Compute Engine VM. The VPC and firewall restrict the network paths. IAP controls who can establish a tunnel. The app separately authenticates the shared training operator or viewer. Read-only database access and a shipment allowlist restrict the viewer. A shared identity cannot establish individual approver attribution.

| Component or tool | What it does and what to know |
|---|---|
| Google Cloud CLI, Compute Engine, VPC firewall and IAP | Provision one VM, install releases and forward approved ports. Use the deployment guides for account, port and IAM requirements. |
| systemd, Uvicorn, FastAPI | Start and supervise the legacy app and viewer, serve HTTP and validate API requests. Startup retries precede the authenticated readiness check. Inspect service logs with journalctl. |
| SQLite, Pydantic | Validate source fields, append revisions and reject stale operator updates. VM disk persistence covers service restarts. Disaster recovery needs a separate restore drill. |
| NumPy and scikit-learn | Generate synthetic training examples, scale features, fit logistic regression and rank review urgency. TF-IDF handles the separate lexical question lookup. |
| Python Decimal and versioned procedure JSON | Compare money exactly and associate each exception with its authorized owner and procedure. |
| HTTPX, OpenRouter or Vertex AI | Send bounded HTTPS planning requests to the selected provider. Model ID and key live in the VM environment file. Two concurrent calls, cached validated results and a timeout bound work per process. |
| Git, GitHub Actions, Ruff, pytest | Version code, lint and exercise contracts in CI. Browser checks use Playwright. Bash and gcloud package a committed release. |
| Docker Compose and Streamlit | The local workshop starts the legacy app plus three independent FDE APIs and a UI. |
| Optional MLflow, Hugging Face Sentence Transformers and FAISS | Track holdout metrics or run the separate dense retrieval experiment. Install only the dependencies for the chosen exercise. |

## AI pipeline for one shipment

```mermaid
flowchart TD
  A["Select permitted case and focus"] --> B{"Four source registers available?"}
  B -->|No| X["Request missing records"]
  B -->|Yes| C["Snapshot order, BOL, scale, freight and Finance revision"]
  C --> D["Deterministic quantity, ticket, price and rate checks"]
  D --> E["Synthetic cutoff probability"]
  D --> F["Match each open code to its procedure and record IDs"]
  F --> G{"Provider configured and findings present?"}
  G -->|Yes| P["Plan ordered review steps"]
  P --> Q{"Exact coverage and valid citations?"}
  Q -->|No or provider failure| L["Local ordered findings"]
  G -->|No| L
  Q -->|Yes| H["Build handoff"]
  E --> H
  L --> H
  H --> J{"Revisions still current?"}
  J -->|No| K["409 · reload case"]
  J -->|Yes| Z["Present two proposals beside Finance journal"]
```

**Training.** The seeded generator produces 800 synthetic examples. A scaler and logistic regression fit on 640. The remaining 160 support holdout reporting. Features are open exception count, ticket age and hours to cutoff. The model estimates whether a case remains open at cutoff. It has no authority over financial holds.

**Inference.** A missing register pauses investigation. A present scale record with missing readings opens a ticket exception. A weight variance beyond 100 kg opens a weight exception; price mismatch also holds billing. Any nonzero billed-minus-agreed freight variance holds payable. A clean result is eligible for human review.

**Retrieval and planning.** The manual question box uses TF-IDF against open procedures and abstains below its similarity threshold. The investigation filters approved procedures by domain and exception, ranks their passages using TF-IDF, and sends the retrieved evidence plus ML triage context to the configured planner. Returned steps must cover every open code exactly once with the correct procedure and records. The model can order work and choose a supporting passage from the retrieved set. The application computes quantities and holds. Provider outages leave the cited local workflow usable.

## Local three-service workshop

| Service | Host port | Upstream and output |
|---|---:|---|
| Legacy operations | 8100 | Authenticated export supplies versioned sales, dispatch, scale and freight records. |
| Checks API | 8101 | Reads an export and returns discrepancies and two proposed dispositions. |
| Risk API | 8102 | Reads an export and predicts cutoff risk. |
| Evidence API | 8103 | Reads an export and retrieves a procedure within the shipment's open exceptions. |
| Streamlit desk | 8501 | Calls the three APIs and checks source versions before presenting results. |

The GCP viewer imports the same pipeline functions in-process and reads SQLite directly. Deploying the viewer does not start the three workshop API servers.

## Concurrent specialist agents

```mermaid
flowchart TD
    A["Authenticated viewer · current case"] --> Q{"Coordinator capacity available?"}
    Q -->|No| B["HTTP 429 · Retry-After"]
    Q -->|Yes| S["Reconcile one revision and score urgency"]
    S --> BA["Billing agent · order, ticket, BOL"]
    S --> FA["Freight agent · invoice and rate card"]
    BA --> V["Validate tool, complete findings and citations per agent"]
    FA --> V
    V --> H["Coordinator merges both reports in requested order"]
    H --> C{"Source and Finance revisions still current?"}
    C -->|Yes| F["Finance reviews both recommendations"]
    C -->|No| R["409 · reload shipment"]
```

The coordinator is deterministic. Two specialist workers run independently on each admitted investigation. Billing checks missing tickets, weight and contract price. Freight checks carrier rates. Each worker builds an evidence packet limited to its own open exceptions. With OpenRouter or Vertex configured, each specialist with findings can issue one planning request on a cache miss. The response must select the prescribed evidence tool for every code, reproduce the records and procedure, and cite a passage retrieved for that exception. Precomputed read-only checks supply the evidence. The model never executes arbitrary tools. An invalid plan, unavailable provider or exhausted provider slot yields a labeled local handoff for that specialist; the other worker can still finish.

The current single-process VM admits four simultaneous investigations, uses eight specialist threads and permits two simultaneous outbound model calls. These are resource limits for the small PoC VM, not measured enterprise throughput. Busy callers receive 429 and a two-second Retry-After. Clients should back off with jitter. Clean domains skip provider calls. Each worker makes at most one outbound call per investigation. Cache entries are local to the process; simultaneous identical misses can still generate duplicate calls.

**Reproduce the burst test.** Run `python -m unittest discover -s tests -p test_showcase.py -v`. The concurrency test submits four authenticated investigations to the HTTP app, waits until eight specialist workers are active, checks the fifth response and retry hint, releases the workers and verifies that the next investigation succeeds and the journal is unchanged. This exercises overload and recovery in-process, without spending model credits.

**Enterprise pilot gate.** Replay the site's measured arrival mix, including hot cases and corrections, against a staging deployment. Record sustained investigations/second, p50/p95 latency, 429 rate, per-agent fallback rate, model spend and stale-revision rate. Agree thresholds with Finance and IT. Multi-instance deployment needs shared admission and provider quotas, durable work dispatch with idempotent revision keys, a shared transactional store and named operator identities. Each new process otherwise multiplies today's local limits.
