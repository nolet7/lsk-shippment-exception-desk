"""Replay scale-ticket corrections against the Operations revision contract."""

import argparse
import hashlib
import json
import os
from contextlib import closing
from pathlib import Path
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from src.operations import store

ID = Annotated[str, Field(pattern=r"^[A-Za-z0-9_-]{1,80}$")]
SCHEMA = """
CREATE TABLE IF NOT EXISTS inbox(id TEXT PRIMARY KEY, digest TEXT NOT NULL, status TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS quarantine(digest TEXT PRIMARY KEY, reason TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS projections(shipment TEXT, revision INTEGER, body TEXT, delivered INTEGER DEFAULT 0,
 PRIMARY KEY(shipment,revision));
"""


class Correction(BaseModel):
    model_config = ConfigDict(extra="forbid")
    event_id: ID
    shipment: ID
    expected_revision: Annotated[int, Field(ge=1)]
    record: store.Scale


def handle(db, raw):
    """Commit the correction, receipt and outbox together before acknowledging."""
    digest = hashlib.sha256(raw).hexdigest()
    with db:
        db.execute("BEGIN IMMEDIATE")
        try:
            event = Correction.model_validate_json(raw)
        except ValidationError:
            db.execute("INSERT OR IGNORE INTO quarantine VALUES (?,?)", (digest, "invalid payload"))
            return "quarantined"
        record = event.record.model_dump_json()
        digest = hashlib.sha256(event.model_dump_json().encode()).hexdigest()
        prior = db.execute("SELECT digest,status FROM inbox WHERE id=?", (event.event_id,)).fetchone()
        if prior and prior[0] == digest:
            return "duplicate" if prior[1] == "accepted" else prior[1]
        if prior:
            db.execute(
                "INSERT OR IGNORE INTO quarantine VALUES (?,?)",
                (digest, "event ID reused with altered content"),
            )
            return "quarantined"
        revision = db.execute(
            "SELECT COALESCE(MAX(revision),0) FROM entries WHERE register='scales' AND shipment=?",
            (event.shipment,),
        ).fetchone()[0]
        if revision != event.expected_revision:
            db.execute(
                "INSERT OR IGNORE INTO quarantine VALUES (?,?)", (digest, "missing or stale source revision")
            )
            db.execute("INSERT INTO inbox VALUES (?,?,?)", (event.event_id, digest, "quarantined"))
            return "quarantined"
        db.execute(
            "INSERT INTO entries(register,shipment,revision,body) VALUES ('scales',?,?,?)",
            (event.shipment, revision + 1, record),
        )
        db.execute("INSERT INTO inbox VALUES (?,?,?)", (event.event_id, digest, "accepted"))
        db.execute(
            "INSERT INTO projections(shipment,revision,body) VALUES (?,?,?)",
            (event.shipment, revision + 1, record),
        )
        return "accepted"


def flush(db, publish):
    for shipment, revision, body in db.execute(
        "SELECT shipment,revision,body FROM projections WHERE delivered=0 ORDER BY shipment,revision"
    ).fetchall():
        publish(f"{shipment}-{revision}", {"shipment": shipment, "revision": revision, **json.loads(body)})
        with db:
            db.execute(
                "UPDATE projections SET delivered=1 WHERE shipment=? AND revision=?", (shipment, revision)
            )


def consume(subscription):
    from google.cloud import firestore, pubsub_v1

    firestore_client = firestore.Client()
    collection = firestore_client.collection("lsk_curriculum_scale_revisions")

    def callback(message):
        try:
            with closing(store.connect()) as db:
                outcome = handle(db, message.data)
                flush(db, lambda key, record: collection.document(key).set(record))
        except Exception:
            message.nack()
            raise
        else:
            print(outcome, flush=True)
            message.ack()

    with pubsub_v1.SubscriberClient() as subscriber:
        job = subscriber.subscribe(
            subscription, callback=callback, flow_control=pubsub_v1.types.FlowControl(max_messages=1)
        )
        try:
            job.result()
        finally:
            job.cancel()
            job.result()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, required=True)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--replay", type=Path)
    group.add_argument("--subscription")
    args = parser.parse_args()
    os.environ["DB_PATH"] = str(args.db)
    store.initialize()
    with closing(store.connect()) as db:
        db.executescript(SCHEMA)
        if args.replay:
            for raw in args.replay.read_bytes().splitlines():
                if raw.strip():
                    print(handle(db, raw))
    if args.subscription:
        consume(args.subscription)


if __name__ == "__main__":
    main()
