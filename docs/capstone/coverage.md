# CTO acceptance and curriculum coverage

For the current completion work and verification gates, use the [curriculum acceptance matrix](../curriculum/acceptance.md). The table below records the earlier baseline.

**Decision requested.** Authorize a shadow trial on one flat-rate lane if reviewers can reproduce both decisions from current evidence, identify the correction owner and complete reviews faster without an increase in erroneous clearances. The PoC proposes actions. Finance signs off in the legacy journal. No savings or production readiness claim follows from synthetic load volume alone.

## Role and task ownership

| Role in the business exercise | Task and acceptance evidence |
|---|---|
| VP, Chief Technology Officer | Set scope and decision rights. At the review, choose expand, repair or stop. |
| Sales & Planning Coordinator | Reconcile PO price against contract and route amendments to the authorized commercial reviewer. |
| Senior Operations Coordinator and Chief Scales Clerk | Validate declared dispatch weight, original ticket, gross and tare. Save a confirmed correction and show the new revision. |
| Senior Transportation Freight Sourcing Analyst | Match carrier invoice to rate card and obtain support for any accessorial. Demonstrate an independent payable hold. |
| Financial Accounting Coordinator | Review billing and payable separately. Record reason and disposition in the journal. |
| Senior Supply Chain Analyst, COE | Sample clean and disputed cases, verify labels and benchmark against earliest-cutoff-first ordering. |
| COE Project Manager | Recruit reviewers, track training, collect adoption and decision time; prepare rollout and renewal decision. |
| Director, Infrastructure and Collaboration; service desk L1 | Own access, release and rollback rehearsal. L1 reproduces stale-feed issues and escalates with case, revision and time. |
| IT Performance and IT Relations Lead | Report reliability, cost per assisted review, adoption and stakeholder feedback. |

## Thirteen-module review

The middle column identifies a runnable path or supplied learning artifact. The final column defines remaining work for full individual sign-off.

| Module | Evidence in this branch | Completion exercise or remaining gate |
|---|---|---|
| 1 · FDE problem structuring | Two independent financial decisions, defined owners and one-lane scope in the README | Interview each owner, compare FDE, ML engineer, architect and consultant responsibilities; document feasibility and trade-offs. |
| 2 · Production Python | Pydantic models, pipeline package, error handling, CI Ruff and pytest | Use Black on new exercise code, pin a reproducible release, add structured request logs and review type coverage. |
| 3 · Backend and APIs | FastAPI JSON services, validation, API keys, HTTP Basic, local OpenAPI docs and separate endpoints | Demonstrate invalid input, 401, 404 and 409. For a named-user pilot, implement JWT issuer/audience checks and role separation. |
| 4 · Data engineering | SQLite source history; batch seeding, paced traffic, revisioned reads | Compare ETL and ELT. Replay a correction; separately design durable event consumption, checkpointing and a document/NoSQL projection. Paced HTTP writes simulate arrivals. |
| 5 · ML lifecycle | Supervised logistic regression, held-out synthetic split, optional MLflow via `python -m labs.track` | Compare hyperparameters and ordering baselines on a frozen sample. Use clustering to explore recurring cases and simulate an offline review-order reward before considering reinforcement learning. |
| 6 · Deep learning and NLP | Optional retrieval lab tokenizes procedure text and computes pretrained transformer embeddings and cross-encoder scores | Explain transfer learning and attention; evaluate classification, span extraction and summary faithfulness on labeled carrier notes. |
| 7 · Prompt and LLM workflows | Zero-shot system prompt, JSON output, bounded time and tokens, deterministic verification and fallback | Compare few-shot prompts, explicit plan/action/observation and a revision pass. Evaluate observable decisions, citations, cost and p95 latency. |
| 8 · RAG | Live scoped lexical lookup and procedure-grounded handoff; optional FAISS dense + lexical retrieval and reranking lab | Test revised or conflicting clauses, larger chunks and metadata filters. Benchmark Chroma and Pinecone on the same corpus before selecting a pilot vector store. |
| 9 · Agents and orchestration | Concurrent billing and freight agents, bounded admission, validated tools, schema and citation checks, focus-aware handoff, revision-bound cache | Compare a LangChain tool workflow with a LlamaIndex retrieval adapter. Evaluate scoped memory, repeated calls and when deterministic lookup suffices. |
| 10 · UI | Streamlit workshop desk and authenticated VM viewer; source transparency and stale-result recovery | Prototype a Gradio reviewer screen, exercise streaming and retry UX, and observe a timed user session. |
| 11 · Cloud and MLOps | GitHub Actions, Docker Compose, GCP systemd releases, readiness and rollback, secret file and bounded provider calls | Rehearse backup/restore; add named identities, budget alerts, sustained rate limits and service-level measurements. Document Azure/AWS equivalents as portability exercises. |
| 12 · Consulting and delivery | Discovery, scoping, shadow pilot, adoption and ROI exercises in the assessment and runbook | Collect baselines and TCO, agree MVP and production gates, present a renewal decision with observed adoption. |
| 13 · Demo and storytelling | Seeded case, correction, separate Finance outcomes, failure path and six-minute demo guide | Submit group service presentations, then solo code, presentation and video for a distinct freight-accrual problem and independent evaluation. |

## Verify the seven business decisions

From the repository root, run `python -m unittest discover -s tests -p test_capstone_acceptance.py -v` after installing the root requirements. This uses a temporary ledger, loads the seven demo scenarios through the store, reads them through the PoC viewer’s snapshot path, and compares the resulting investigation to the Finance answer key. It also checks that investigation leaves the journal unchanged.

## Practical AI experiment

From the repository root in a separate Python environment:

```bash
python -m pip install -r labs/retrieval/requirements.txt
python -m labs.retrieval.evaluate
```

The lab downloads two pretrained models on the first run. It scopes candidate procedures to each synthetic case, treats each short versioned procedure as one chunk, embeds text, searches FAISS by inner product on normalized vectors, combines dense and TF-IDF scores, and reranks the top two. The output compares four methods against four labeled queries. This tiny exercise illustrates components and supplies no production accuracy estimate. The deployed viewer remains independent of these downloads.

## Acceptance sequence and evidence to retain

1. **Discover and frame.** Walk a manual dispute with Sales, Dispatch, Scales, Freight and Finance. Record active minutes, screens, missing fields and who can authorize a correction.
2. **Build and deploy.** Show each workshop service through its HTTP contract, then show the integrated GCP viewer using the same pipeline. Exercise clean, freight-only, corrected-weight, contract-price, missing-ticket and combined cases. Save expected and observed outcomes and evidence IDs.
3. **Challenge the controls.** Open a case, change its source revision, then submit the old investigation. Expect 409. Test missing records, invalid credentials, an out-of-scope case, provider unavailability and an invented citation. Confirm the viewer creates zero Finance revisions. A passing synthetic batch establishes transport and persistence, not model accuracy.
4. **Translate and influence.** Compare manual and assisted median review times on matched unseen cases. Count false clearances separately for billing and payable. Calculate monthly capacity value as eligible volume × adoption × minutes saved ÷ 60 × loaded hourly cost. Subtract inference, VM, support and change costs. Report sample size and unresolved discrepancies.
5. **Solo finale and handoff.** Submit a distinct month-end freight accrual case with code, slides, narrated video, reviewer rubric and reproduction steps. Use the assessment for the five playbooks, thirty interview questions and two practice exams. Schedule live review, independent grading and subsequent client mentoring with the program organizers. The 50+ hours, live sessions, marketplace and mentoring are program activities.

[Deployment and external viewer access](../../deploy/poc/README.md) · [Scenario answer key](../../demos/README.md) · [Assessment and playbooks](../../delivery/assessment.md)
