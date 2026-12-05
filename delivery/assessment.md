# Field playbooks and assessment
## Discovery to demo, first 30 days
Days 1–5: walk a clean load and a disputed load with Scales, Operations and Accounting. Record the first decision each person can make. Days 6–10: confirm who owns each source, tolerance and approval. Days 11–20: replay 20 historical cases in shadow mode with Freight Sourcing. Days 21–30: compare operator decisions with tool recommendations, present unresolved cases, and agree an expansion or repair decision.
## Prototype to production
Version field maps, procedures, model, image and UI together. Start in one lane/site with read-only access. Mirror traffic, compare outcomes, then move to a limited cohort. Rehearse loss of a feed and restore against a known load. Roll back the whole release if corrected tickets still produce stale evidence.
## Agent deployment
Scope evidence to site, shipment, role and document revision before search. Log tool/record IDs, policy revision, token spend, deadline and review result. Test price changes, missing evidence and unapproved payment requests. Validate cited claims against passages. Keep human approval outside the model.
## Customer data integration
Request order lines, BOLs, original and corrected tickets, rate cards and carrier invoice lines. Join by stable IDs. Capture event and arrival times. Quarantine unmatched references, conflicting units and duplicate current revisions. Reconcile source counts each shift. Reprocess one corrected ticket twice and verify a single active revision.
## Thirty interview questions and model answers
1. Who benefits first? Scales and Finance can resolve a documented weight discrepancy before billing review.
2. Which stakeholder owns a lane surcharge? In the proposed pilot, Freight Sourcing checks the carrier agreement and supporting evidence.
3. What starts the workflow? Arrival of a finalized load ticket or downstream invoice event.
4. What does Finance see? Separate customer-billing and carrier-payable dispositions.
5. Why separate them? A carrier charge can be disputed even when shipment quantity and customer price agree.
6. Why use decimal arithmetic? Contract and invoice amounts require exact cents.
7. Which unit risk matters? Short tons and metric tonnes differ; reject unlabeled quantities.
8. What is net weight? Gross less tare on a matched, current ticket.
9. How do corrections work? Link superseding revisions and replay derived decisions.
10. How do you detect duplicates? Check stable source IDs and revision keys.
11. What is the supervised label? Exception still open at the billing cutoff fixed at scoring time.
12. What causes leakage? A post-resolution note entered after scoring.
13. Which baseline? Compare the model with earliest-cutoff-first at the same review capacity.
14. Why cluster? Find recurring lane or site patterns and have operators validate their meaning.
15. Where can RL help? Simulate review ordering offline with a penalty for missed cutoffs.
16. What does NLP extract? Shipment ID, lane, fee code and charge from a carrier note.
17. How do you verify extraction? Match each field to a source span, currency and unit.
18. What does lexical retrieval do well? Exact exception names, document IDs and charge codes.
19. How do you test semantic retrieval? Compare paraphrase recall on a frozen query set.
20. What if policies disagree? Identify the conflict, cite both versions where allowed and route for review.
21. Why bound the agent? Control latency, cost and repeated lookups.
22. How do you scope memory? Key it by case, site and authorized user, with expiry.
23. How do you test denial? Query a different site's confidential lane rate and inspect the result and trace.
24. When must the UI abstain? Missing or contradictory evidence prevents a supported recommendation.
25. What does IT monitor? Source freshness, request failure, evidence quality, support incidents and cost.
26. How is release reversed? Restore compatible app, policy index and model versions and rerun fixtures.
27. How do you measure time savings? Observe active minutes on matched exception types and volumes.
28. What makes ROI credible? Report adoption, workload, incremental support cost and Finance validation.
29. What if the demo breaks? Show an identified replay with the last verified request ID.
30. What justifies expansion? Quality gates, positive unit economics, operational support and sponsor acceptance.
## Practice exam A
1. A ticket reads 34,760 kg gross and 15,000 kg tare against 20,000 kg BOL. Calculate the variance and route it. 2. A flat USD 880 carrier invoice cites a USD 800 rate. Which amount needs supporting evidence? 3. A scale event arrives twice. How do you avoid double counting? 4. Name an ML feature unavailable at scoring. 5. Which approval governs customer price changes?
Key: 1. Net 19,760 kg, delta -240 kg, Scales review. 2. USD 80. 3. Unique event and revision plus idempotent upsert. 4. Final case-resolution time. 5. Named commercial authority, after Sales & Planning verifies the effective agreement.
## Practice exam B
1. Freight alone differs. Which queue is held? 2. Two sites have different clauses. How do you prevent cross-site answers? 3. A corrected ticket arrives after index build. What expires? 4. How do you verify recovery after rollout? 5. If 200 exceptions save six minutes each at 50% adoption, how much capacity is released?
Key: 1. Carrier invoice review. 2. Authorize by site before retrieval and test denial. 3. Superseded snapshot, index entries and dependent caches. 4. Roll back versions then repeat clean, discrepancy and missing-evidence fixtures. 5. Ten hours per month. Score each exam 0–2 per answer for result and rationale; target 8/10.
