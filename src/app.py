"""Read-only, single-site training services using fictional finalized shipment snapshots."""
import json
import os
import secrets
from decimal import Decimal
from functools import lru_cache
from pathlib import Path

import httpx
import numpy as np
from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, Field
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from src.operations import store

DATA = Path(__file__).resolve().parents[1] / "data"
PROCEDURES = json.loads((DATA / "procedures.json").read_text())


def shipment(case_id):
    url = os.getenv("OPERATIONS_URL")
    if url:
        try:
            response = httpx.get(f"{url}/api/source-packets/{case_id}",
                                 headers={"X-API-Key": os.getenv("DEMO_API_KEY", "")}, timeout=4)
            if response.status_code == 404:
                raise HTTPException(404, "Unknown shipment")
            response.raise_for_status()
            packet = response.json()
        except httpx.HTTPError as exc:
            raise HTTPException(503, "Operations source unavailable") from exc
    else:
        store.initialize()
        packet = store.source_packet(case_id)
    if not packet:
        raise HTTPException(404, "Unknown shipment")
    missing = sorted(set(store.SOURCE_REGISTERS) - packet.keys())
    if missing:
        raise HTTPException(409, {"awaiting_registers": missing})
    snapshot = {"id": case_id}
    revisions = []
    for name in store.SOURCE_REGISTERS:
        snapshot.update(packet[name]["record"])
        revisions.append(f"{name}-{packet[name]['revision']}")
    snapshot["source_version"] = case_id + "/" + "/".join(revisions)
    return snapshot


def reconcile(s: dict) -> dict:
    issues = {}
    net = None
    if not s["ticket"] or s["gross_kg"] is None or s["tare_kg"] is None:
        issues["TICKET"] = [s["order"], s["bol"]]
    else:
        net = s["gross_kg"] - s["tare_kg"]
        if net <= 0 or abs(net - s["bol_kg"]) > 100:
            issues["WEIGHT"] = [s["ticket"], s["bol"]]
    if Decimal(s["po_usd_per_t"]) != Decimal(s["contract_usd_per_t"]):
        issues["PRICE"] = [s["order"], "DEMO-SALES-CONTRACT"]
    variance = Decimal(s["freight_usd"]) - Decimal(s["rate_usd"])
    if variance:
        issues["FREIGHT"] = [s["invoice"], s["rate_card"]]
    return {"source_version": s["source_version"], "shipment": s["id"], "net_kg": net,
            "weight_delta_kg": None if net is None else net - s["bol_kg"],
            "freight_delta_usd": str(variance),
            "billing": "hold" if issues.keys() & {"TICKET", "WEIGHT", "PRICE"} else "ready_for_review",
            "carrier_invoice": "hold" if "FREIGHT" in issues else "ready_for_review",
            "exceptions": issues}


@lru_cache(maxsize=1)
def estimator():
    rng = np.random.default_rng(17)
    features = np.column_stack([rng.integers(0, 5, 800), rng.integers(0, 12, 800),
                                rng.integers(1, 25, 800)])
    logits = -1.8 + .8 * features[:, 0] + .19 * features[:, 1] - .16 * features[:, 2]
    labels = rng.random(800) < 1 / (1 + np.exp(-logits))
    model = make_pipeline(StandardScaler(), LogisticRegression()).fit(features[:640], labels[:640])
    return model, features[640:], labels[640:]


def priority(s: dict) -> dict:
    values = [len(reconcile(s)["exceptions"]), s["ticket_age_h"], s["hours_to_cutoff"]]
    return {"source_version": s["source_version"], "shipment": s["id"], "probability_open_at_cutoff": round(float(
        estimator()[0].predict_proba([values])[0, 1]), 3), "model": "synthetic-v1"}


def evidence(s: dict, question: str) -> dict:
    issues = reconcile(s)["exceptions"]
    result = {"source_version": s["source_version"], "status": "review", "shipment": s["id"]}
    if not issues:
        return result
    codes = list(issues)
    vec = TfidfVectorizer(stop_words="english")
    docs = [f'{c} {PROCEDURES[c]["action"]}' for c in codes]
    matrix = vec.fit_transform(docs)
    scores = (matrix @ vec.transform([question]).T).toarray().ravel()
    i = int(scores.argmax())
    if scores[i] < .18:
        return result
    c = codes[i]
    return {"source_version": s["source_version"], "status": "draft", "exception": c, **PROCEDURES[c], "records": issues[c]}


def authorize(x_api_key: str = Header(default="")):
    expected = os.getenv("DEMO_API_KEY")
    if not expected or not secrets.compare_digest(expected.encode("utf-8"), x_api_key.encode("utf-8")):
        raise HTTPException(401, "Valid demo API key required")


class Question(BaseModel):
    question: str = Field(min_length=1, max_length=400)


def api(title):
    app = FastAPI(title=title, dependencies=[Depends(authorize)])
    return app


rules, risk, assistant = api("Shipment checks"), api("Cutoff risk"), api("Evidence desk")


@rules.get("/v1/shipments/{case_id}/checks")
def checks(case_id: str):
    return reconcile(shipment(case_id))


@risk.get("/v1/shipments/{case_id}/risk")
def predict(case_id: str):
    return priority(shipment(case_id))


@assistant.post("/v1/shipments/{case_id}/evidence")
def answer(case_id: str, body: Question):
    return evidence(shipment(case_id), body.question)
