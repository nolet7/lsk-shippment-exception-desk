"""FastAPI entry points for the local three-service deployment."""
import os
import secrets

import httpx
from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from src.operations import store
from src.pipeline.checks import reconcile
from src.pipeline.evidence import PROCEDURES, evidence
from src.pipeline.risk import estimator, priority

__all__ = ["PROCEDURES", "assistant", "estimator", "evidence", "priority", "reconcile", "risk", "rules", "shipment"]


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


def authorize(x_api_key: str = Header(default="")):
    expected = os.getenv("DEMO_API_KEY")
    if not expected or not secrets.compare_digest(expected, x_api_key):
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
