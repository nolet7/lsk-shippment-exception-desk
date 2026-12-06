"""Run against an empty PostgreSQL test database with an administrator DSN."""
import json
import os
from pathlib import Path

import psycopg

from deploy.enterprise.import_ledger import publish
from src.enterprise import database


def main():
    dsn = os.environ["LSK_DATABASE_DSN"]
    with psycopg.connect(dsn, autocommit=True) as admin:
        admin.execute("CREATE ROLE lsk_runtime; CREATE ROLE lsk_ingest")
        admin.execute(Path("deploy/enterprise/schema.sql").read_text())
        admin.execute("INSERT INTO sites VALUES ('north'),('south')")
        admin.execute("INSERT INTO reviewer_sites VALUES ('reviewer-a','north'),('reviewer-b','south')")
        sale = {"order": "PO-1", "product": "Sugar", "ordered_kg": 20, "po_usd_per_t": "5",
                "contract_usd_per_t": "5", "hours_to_cutoff": 2}
        fixture = ("sales", "NORTH-101", 1, json.dumps(sale))
        with psycopg.connect(dsn) as ingest:
            ingest.execute("SET ROLE lsk_ingest")
            publish(ingest, "north", [fixture])
            publish(ingest, "north", [fixture])
            try:
                publish(ingest, "south", [fixture])
            except ValueError:
                pass
            else:
                raise AssertionError("Cross-site import accepted")
    os.environ["LSK_DATABASE_DSN"] = psycopg.conninfo.make_conninfo(dsn, options="-c role=lsk_runtime")
    assert list(database.records("reviewer-a")) == ["NORTH-101"]
    assert database.records("reviewer-b", "NORTH-101") == {}
    assert database.query("SELECT reserve_review(%s, %s, %s)", ("reviewer-a", 1, 1)) == [(True,)]
    assert database.query("SELECT reserve_review(%s, %s, %s)", ("reviewer-a", 1, 1)) == [(False,)]
    database.write_event("reviewer-a", "NORTH-101", "delivered", [])
    assert len(database.recent("reviewer-a")) == 1
    assert database.recent("reviewer-b") == []


if __name__ == "__main__":
    main()
