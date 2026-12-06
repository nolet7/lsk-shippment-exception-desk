"""Billing and freight specialists retrieve evidence and prepare scoped reports."""
import json
import logging
import os
import re
from time import monotonic

from src.guardrails.plan import TOOLS, ReviewRequired
from src.llm.planner import live_plan, model_plan
from src.rag.evidence import PROCEDURES
from src.rag.retrieval import retrieve

LOG = logging.getLogger("uvicorn.error")
DOMAINS = {"billing": ("Billing agent", {"TICKET", "WEIGHT", "PRICE"}),
           "freight": ("Freight agent", {"FREIGHT"})}
FOCUS = {"finance": "Finance handoff", "billing": "Customer billing first", "freight": "Carrier payable first"}


def finding(code, s, checks):
    if code == "WEIGHT":
        return f"Scale net {checks['net_kg']:,} kg; BOL {s['bol_kg']:,} kg; signed difference {checks['weight_delta_kg']:,} kg."
    if code == "TICKET":
        return "A complete ticket with gross and tare readings is required."
    if code == "PRICE":
        return f"PO USD {s['po_usd_per_t']} per tonne; contract USD {s['contract_usd_per_t']} per tonne."
    return f"Carrier invoice USD {s['freight_usd']}; flat rate USD {s['rate_usd']}; difference USD {checks['freight_delta_usd']}."


def specialist(domain, checks, snapshot, focus, question="", *, allow_model=True):
    started = monotonic()
    name, allowed = DOMAINS[domain]
    facts = {}
    missing = []
    for code, refs in checks["exceptions"].items():
        if code in allowed:
            proc = PROCEDURES[code]
            passages = retrieve(domain, code, f"{finding(code, snapshot, checks)} {proc['action']} {FOCUS[focus]}")
            if question:
                relevant = retrieve(domain, code, question)
                if relevant:
                    passages = relevant
            if not passages:
                missing.append(code)
            facts[code] = {"passages": passages, "owner": proc["owner"], "action": proc["action"], "procedure": proc["ref"],
                           "records": refs, "finding": finding(code, snapshot, checks), "tool": TOOLS[code]}
    order = sorted(facts)
    engine = "Local ML triage and procedure lookup"
    warning = ""
    receipt = None
    for fact in facts.values():
        fact["citation"] = fact["passages"][0]["id"] if fact["passages"] else ""
    evidence_ids = [ref for fact in facts.values() for ref in fact["records"]]
    safe_ids = all(isinstance(ref, str) and re.fullmatch(r"[A-Za-z0-9._:/-]{1,120}", ref) for ref in evidence_ids)
    provider = os.getenv("LSK_AI_PROVIDER", "vertex").lower()
    prefix = "VERTEX" if provider == "vertex_native" else provider.upper()
    model = os.getenv(prefix + "_MODEL", "").strip()
    key = os.getenv(prefix + "_API_KEY")
    pattern = r"[A-Za-z0-9._-]+/[A-Za-z0-9._:-]+" if provider == "openrouter" else r"[A-Za-z0-9._-]+"
    if missing:
        warning = "Missing approved policy evidence. Manual review required."
    elif not safe_ids:
        warning = "Record identifier failed outbound validation. Local review required."
    elif allow_model and facts and provider in {"vertex", "vertex_native", "openrouter"} and (key or provider == "vertex_native") and re.fullmatch(pattern, model):
        packet = json.dumps({"agent": name, "focus": FOCUS[focus], "source_version": checks["source_version"],
                             "findings": facts, "triage": snapshot["_triage"], "cutoff_hours": snapshot["hours_to_cutoff"],
                             "tools": {code: TOOLS[code] for code in facts}}, sort_keys=True)
        try:
            if question:
                choices, receipt = live_plan(provider, model, packet)
            else:
                choices = model_plan(provider, model, packet)
            order = [code for code, _ in choices]
            for code, citation in choices:
                facts[code]["citation"] = citation
            label = "OpenRouter" if provider == "openrouter" else "Gemini"
            engine = f"{label} investigation planner · {model}"
        except ReviewRequired as exc:
            warning = str(exc)
    elif allow_model and facts and (model or key or provider != "vertex"):
        warning = "Model configuration is incomplete or unsupported. Using local triage."
    LOG.info("agent=%s findings=%d fallback=%s elapsed_ms=%.1f engine=%s",
             domain, len(facts), bool(warning), (monotonic() - started) * 1000, engine)
    return {"agent": name, "elapsed_ms": round((monotonic() - started) * 1000), "engine": engine, "receipt": receipt, "warning": warning, "facts": [facts[code] for code in order]}
