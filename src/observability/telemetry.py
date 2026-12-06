"""Separate operational store. Never write telemetry into the Finance ledger."""
import json
import logging
import os
import sqlite3
from contextlib import closing
from pathlib import Path

from src.enterprise import access
from src.enterprise import database as enterprise_database


def database():
    legacy = Path(os.getenv("DB_PATH", "lsk-operations.db"))
    path = os.getenv("LSK_TELEMETRY_DB", str(legacy.with_name("lsk-telemetry.db")))
    db = sqlite3.connect(path, timeout=2)
    db.row_factory = sqlite3.Row
    db.execute("""CREATE TABLE IF NOT EXISTS events
                  (id INTEGER PRIMARY KEY, created TEXT DEFAULT CURRENT_TIMESTAMP,
                   shipment TEXT NOT NULL, outcome TEXT NOT NULL, reports TEXT NOT NULL)""")
    return db


def record(case, outcome, run=None, journal=None):
    reports = []
    if run and outcome == "delivered":
        for agent in run["agents"]:
            billing = agent["agent"] == "Billing agent"
            human = (journal or {}).get("billing" if billing else "payable")
            proposed = run["checks"]["billing" if billing else "carrier_invoice"]
            reports.append({"agent": agent["agent"], "engine": agent["engine"], "ms": agent["elapsed_ms"],
                            "warning": agent["warning"], "findings": len(agent["facts"]),
                            "model": run["risk"]["model"], "risk": run["risk"]["probability_open_at_cutoff"],
                            "policy_refs": [f["citation"] for f in agent["facts"] if f["citation"]],
                            "proposal": proposed,
                            "cited": sum(bool(f["citation"]) for f in agent["facts"]),
                            "agreement": human == proposed if human in {"hold", "ready_for_review"} else None})
    write_event(case, outcome, reports)


def record_chat(case, role, revision, elapsed_ms, result):
    receipt = result.get("receipt") or {}
    passages = {f["citation"] for r in result.get("reports", []) for f in r["facts"] if f["citation"]}
    detail = {"role": role, "revision": revision, "ms": elapsed_ms, "trace": result.get("trace", []),
              "model": receipt.get("served_model") or result.get("configured_model"),
              "provider_id": receipt.get("request_id"), "assembly": receipt.get("assembly"),
              "reason": result.get("model_note"), "passages": sorted(passages)}
    write_event(case, "chat: " + result.get("outcome", "local"), [detail])


def write_event(case, outcome, reports):
    if access.enabled():
        try:
            enterprise_database.write_event(access.principal.get(), case, outcome, reports)
        except enterprise_database.StoreUnavailable:
            logging.getLogger("uvicorn.error").exception("Enterprise review audit unavailable")
        return
    if os.getenv("LSK_PILOT_SNAPSHOT"):
        # Cloud Run collects stdout. Keep the UI cache disposable and the operational record in Cloud Logging.
        print(json.dumps({"event": "pilot_review", "shipment": case, "outcome": outcome, "reports": reports}), flush=True)
    try:
        with closing(database()) as db, db:
            db.execute("INSERT INTO events(shipment,outcome,reports) VALUES (?,?,?)",
                       (case, outcome, json.dumps(reports)))
            db.execute("DELETE FROM events WHERE id <= (SELECT MAX(id)-10000 FROM events)")
    except sqlite3.Error:
        logging.getLogger("uvicorn.error").exception("Investigation telemetry unavailable")


def recent(cases):
    if not cases:
        return []
    placeholders = ",".join("?" for _ in cases)
    with closing(database()) as db:
        rows = db.execute(f"SELECT * FROM events WHERE shipment IN ({placeholders}) ORDER BY id DESC LIMIT 1000",
                          tuple(cases)).fetchall()
    return [{**dict(row), "reports": json.loads(row["reports"])} for row in rows]
