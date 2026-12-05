"""Scoped retrieval from versioned shipment procedures."""
import json
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer

from src.pipeline.checks import reconcile

DATA = Path(__file__).resolve().parents[2] / "data"
PROCEDURES = json.loads((DATA / "procedures.json").read_text())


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
