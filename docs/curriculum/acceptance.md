# Curriculum completion and enterprise acceptance

This track branches from enterprise staging and adds isolated exercises. The capstone branch contains the cumulative work. The five existing Operations apps still own records, corrections and financial approvals.

## Reproduce the core checks

Use Python 3.11 with `python -m pip install -r labs/curriculum/requirements-core.lock`. The lock covers the core exercises and existing local app; optional adapter requirements live beside the labs. Run `python -m unittest discover -s tests -v`, which exercises correction replay, model and retrieval evaluation, scoped memory, the prompt harness, and the accrual preview without cloud credentials.

## Evidence by module

| Modules | Reproducible evidence | Acceptance still open |
|---|---|---|
| 1 and 12 · Discovery and consulting | Discovery and pilot brief below, assessment playbooks and measured-value harness | Sponsor and operator interviews, observed adoption, and sign-off |
| 2 and 3 · Python and APIs | Black-scoped lab code, Ruff and automated tests; existing FastAPI contracts and new freight close API | Enterprise departmental permissions remain separate from the role selector. Verify actual site assignments and validate a release from a clean environment. |
| 4 · Data engineering | [Correction processing](data.md), batch and replay exercise, optional Pub/Sub consumer and Firestore projection | Run the cloud adapter with approved synthetic data; production live integration needs shared state, dead-letter routing and source reconciliation |
| 5 and 6 · ML and NLP | [Benchmark and NLP exercises](evaluation.md), labeled fixtures, portable model, MLflow adapter, clustering and RL simulation | Evaluate on an approved representative holdout, promote versioned models and validate pretrained NLP outputs |
| 7–10 · Prompts, RAG, agents and UI | [Prompt variants, role-scoped memory and Gradio](agents.md), live desk and [vector comparisons](evaluation.md) | Run provider and hosted vector comparisons, gather reviewer feedback and establish acceptance thresholds |
| 11 · Deployment and observability | Existing GCP deployments, local/CI exercises, standalone accrual image and go-live checklist below | Live Vertex receipt on enterprise, IAP positive and negative tests, backup/restore, load and rollback rehearsal |
| 13 · Delivery | [Solo project, presentation, video renderer and rubric](../../capstone/accrual/README.md) | Group presentation, independent assessor's score and program submission |

Live sessions, program mentoring, the job marketplace and certification are external program activities. Practice exams and the five playbooks remain in [assessment](../../delivery/assessment.md).

## Discovery and pilot brief

**Problem decomposition.** For each shipment, determine source completeness, operational discrepancies, commercial discrepancies, then the two independent Finance decisions. Check whether the original reports carry stable shipment IDs and observation times. Quantify where the as-of data is incomplete. Treat risk scoring as queue prioritization and lead with deterministic rules for financial logic.

| Role | Discovery question | Evidence to collect |
|---|---|---|
| Scales and Dispatch | What marks a verified correction and what is the normal lag? | Event fields, revisions, correction counts and escalation path |
| Sales and Freight Sourcing | Which price or rate applies to the shipment and effective date? | Authorized contract source, exceptions and ownership |
| Finance | Which evidence changes billing or payable, and who signs off? | Matched manual decisions, review time, false clearances |
| IT and COE | Who owns feeds, access, incident response, adoption and spend? | Scope, permissions, service levels and change owner |

FDE coordinates discovery, builds and validates the workflow in the customer environment. The ML engineer owns model methodology and evaluation. The solutions architect owns cross-system fit and design constraints. The consultant advances adoption, governance and the value case. Roles can overlap; name a decision owner for each finding.

Use a matched review worksheet to compare workflow modes. Counterbalance the order and report the cohort and sample size. The bundled file is synthetic:

```bash
python -m labs.curriculum.pilot_measure data/curriculum_review_timing.csv \
  --monthly-cases 400 --adoption .75 --loaded-rate 60 --operating-cost 100
```

A successful pilot demonstrates source accuracy, independent Finance sign-off and no increased false clearances on the reviewed cohort. Agree time and cost thresholds with the sponsor before collecting observations. Use measured adoption and actual operating costs in the renewal or scale decision.

## Enterprise release evidence

1. Restore an authorized Cloud SQL backup to a separate staging instance, replay a verified source revision and compare source, result and audit history.
2. Run a matched load test at the expected arrival rate. Measure p95, queue coverage, quota saturation, provider fallback and cost per review. The current enterprise queue caps the candidate list before scoring; validate pagination or server-side ranking before a large-site rollout.
3. Verify two IAP identities and cross-site denial, a valid Vertex tool trace, an unavailable-model fallback and an unchanged Finance journal.
4. Rehearse a return to the prior image and compatible database schema. Record rollback time and the health, authorization and case checks used to accept recovery.
5. Give Finance, Ops and support the runbook and ownership matrix. Record a go/hold/stop decision, due dates and any renewal milestones.
