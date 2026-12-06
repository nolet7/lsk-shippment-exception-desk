# Data integration and replay

**Mandate.** A verified scale correction should remove a billing hold when warranted, preserve the independent freight discrepancy, and leave the Finance journal untouched. This lab demonstrates the interface before connecting live source systems.

| Component | Purpose |
|---|---|
| Pub/Sub | Delivers correction events at least once. The consumer acknowledges after the SQL transaction and projection attempt. |
| SQLite | Durable single-consumer lab ledger. An inbox deduplicates event IDs, the Operations table holds revisions, and an outbox stages projection work in the same transaction. |
| Firestore | NoSQL read projection keyed by shipment and revision. A retry overwrites the same immutable revision document. |
| Pydantic | Validates the event and reuses the existing scale record schema. |
| Quarantine | Records invalid and stale events by digest. Investigate before issuing a corrected event with a fresh ID. |

Run from the repository root in an environment with the root requirements:

```bash
python -m labs.curriculum.events --db /tmp/lsk-events.db --replay data/curriculum_events.jsonl
python -m unittest discover -s tests -p test_curriculum_events.py -v
```

A fresh database prints accepted, duplicate, quarantined. Read the test for the resulting billing and freight decisions and projection retry. This local path needs no Google Cloud resources.

To run the cloud adapter, install `labs/curriculum/requirements-stream.txt`, configure Application Default Credentials or an emulator, create a Pub/Sub topic and subscription, and provide a Firestore database in the selected Google project. Start the same module with `--subscription projects/PROJECT/subscriptions/SUBSCRIPTION`. Publish each fixture line as a message body. Use a dedicated disposable synthetic project or emulator. Check the inbox and the projection collection `lsk_curriculum_scale_revisions`. This job uses one outstanding message and a durable local SQLite file. A shared production consumer needs a shared transactional inbox and outbox, durable replay and supervised dead-letter handling.

**ETL and ELT.** The correction consumer validates and normalizes before writing its ledger and projection, an ETL exercise. The enterprise importer can retain immutable approved source revisions for subsequent SQL views and analytics, an ELT exercise when transformations run after load. Document event ownership, idempotency keys and stale-event policy before connecting real systems.
