# Independent freight accrual capstone

**CTO request.** Give Finance a reproducible month-end estimate for freight already delivered but not invoiced by close. Preserve the source evidence and identify rows that need intervention. Finance owns the posting decision.

```bash
python -m capstone.accrual.service
python -m unittest discover -s tests -p test_freight_accrual.py -v
```

The synthetic November close proposes **USD 1,050.05** across two shipments. The December invoice for A-1001 is outside the November evidence cutoff. A-1002 was invoiced by close, A-1003 needs a rate card, and A-1004 was delivered the next month. For a standalone service locally, set `LSK_ACCRUAL_API_KEY`, then run `uvicorn capstone.accrual.service:app --port 8120` and post the fixture to `/v1/accrual/preview` with an `X-API-Key` header. A Dockerfile is provided for an isolated staging deployment. The app assumes single-currency USD and receives whole shipment revisions. It never posts a ledger entry.

## Delivery and independent assessment

Use the [presentation and talk track](presentation.md) to demo historical replay, missing evidence, and the Finance handoff. Have a separate reviewer run the test suite and score the result:

| Criterion | Points | Evidence |
|---|---:|---|
| Accurate as-of cutoff logic and decimal totals | 30 | Reproduce the answer and exercise the December evidence boundary. |
| Evidence and manual-review behavior | 20 | Trace each proposed accrual to the BOL and rate card. |
| Repeatability, API access and conflicting revision handling | 20 | Run the CLI and the API tests. |
| Clear executive narrative and measured value | 20 | Explain the close risk and compare with a timed manual review. |
| Operational handoff | 10 | Explain who resolves incomplete evidence and who posts. |

Independent score and sponsor feedback are collected during the actual review. Do not use the synthetic sample as a measured business outcome.

To render the synthetic narrated walkthrough, install FFmpeg with the drawtext and libflite filters and run `python -m capstone.accrual.render_demo --output /tmp/lsk-freight-accrual.mp4`. The video derives the displayed total from the implementation. In an assessed live demo, use your own narration, run the CLI and have the reviewer select an unseen case.
