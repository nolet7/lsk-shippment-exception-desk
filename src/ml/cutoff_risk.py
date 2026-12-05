"""Synthetic cutoff risk model and inference features."""
from functools import lru_cache

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from src.pipeline.checks import reconcile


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
