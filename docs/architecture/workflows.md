# Architecture and service inventory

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

**Retrieval and planning.** The manual question box uses TF-IDF against open procedures and abstains below its similarity threshold. The investigation retrieves its procedures directly by exception code and sends a structured evidence packet to the configured planner. Returned steps must cover every open code exactly once with the correct procedure and records. The model can order work. The application computes quantities and holds. Provider outages leave the cited local workflow usable.

## Local three-service workshop

| Service | Host port | Upstream and output |
|---|---:|---|
| Legacy operations | 8100 | Authenticated export supplies versioned sales, dispatch, scale and freight records. |
| Checks API | 8101 | Reads an export and returns discrepancies and two proposed dispositions. |
| Risk API | 8102 | Reads an export and predicts cutoff risk. |
| Evidence API | 8103 | Reads an export and retrieves a procedure within the shipment's open exceptions. |
| Streamlit desk | 8501 | Calls the three APIs and checks source versions before presenting results. |

The GCP viewer imports the same pipeline functions in-process and reads SQLite directly. Deploying the viewer does not start the three workshop API servers.
