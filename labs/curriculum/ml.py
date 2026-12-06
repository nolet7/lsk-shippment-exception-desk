"""Evaluate and serialize the cutoff model on reproducible synthetic data."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from sklearn.cluster import KMeans
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler


def simulate_policy():
    """Two-state MDP. A proactive review costs effort and lowers tomorrow's backlog."""
    rng = np.random.default_rng(31)
    q = np.zeros((2, 2))
    state = 0
    for step in range(6000):
        action = int(rng.integers(2)) if rng.random() < 0.15 else int(np.argmax(q[state]))
        reward = -2 * state - 0.6 * action
        next_state = int(rng.random() < (0.12 if action else (0.75 if state else 0.35)))
        q[state, action] += 0.1 * (reward + 0.9 * max(q[next_state]) - q[state, action])
        state = next_state
    return {
        "learned_actions": q.argmax(axis=1).tolist(),
        "q_values": q.round(4).tolist(),
        "actions": ["regular queue", "proactive review"],
    }


def benchmark():
    rng = np.random.default_rng(17)
    x = np.column_stack([rng.integers(0, 5, 1200), rng.integers(0, 12, 1200), rng.integers(1, 25, 1200)])
    logits = -1.8 + 0.8 * x[:, 0] + 0.19 * x[:, 1] - 0.16 * x[:, 2]
    y = rng.random(len(x)) < 1 / (1 + np.exp(-logits))
    validation = {}
    for weight in (0.01, 0.1, 1.0, 10.0):
        model = make_pipeline(StandardScaler(), LogisticRegression(C=weight)).fit(x[:720], y[:720])
        validation[weight] = brier_score_loss(y[720:960], model.predict_proba(x[720:960])[:, 1])
    chosen = min(validation, key=validation.__getitem__)
    model = make_pipeline(StandardScaler(), LogisticRegression(C=chosen)).fit(x[:960], y[:960])
    test_x, test_y = x[960:], y[960:]
    probability = model.predict_proba(test_x)[:, 1]
    rank = np.argsort(-probability, kind="stable")
    baseline = np.argsort(test_x[:, 2], kind="stable")
    width = 48
    scaler = model[0]
    classifier = model[1]
    groups = KMeans(n_clusters=3, n_init=10, random_state=17).fit(scaler.transform(x[:960]))
    artifact = {
        "schema_version": 1,
        "features": ["exception_count", "ticket_age_h", "hours_to_cutoff"],
        "mean": scaler.mean_.tolist(),
        "scale": scaler.scale_.tolist(),
        "coefficients": classifier.coef_[0].tolist(),
        "intercept": classifier.intercept_[0].item(),
        "data_sha256": hashlib.sha256(x.tobytes() + y.tobytes()).hexdigest(),
    }
    scores = {
        "test_rows": len(test_y),
        "review_capacity": width,
        "selected_C": chosen,
        "average_precision": average_precision_score(test_y, probability),
        "brier": brier_score_loss(test_y, probability),
        "model_hits": int(test_y[rank[:width]].sum()),
        "cutoff_baseline_hits": int(test_y[baseline[:width]].sum()),
        "cluster_centers": scaler.inverse_transform(groups.cluster_centers_).round(3).tolist(),
        "rl_simulation": simulate_policy(),
    }
    return artifact, scores


def predict(artifact, values):
    normalized = (np.asarray(values) - artifact["mean"]) / artifact["scale"]
    logit = normalized @ artifact["coefficients"] + artifact["intercept"]
    return float(1 / (1 + np.exp(-logit)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--mlflow", action="store_true")
    args = parser.parse_args()
    artifact, scores = benchmark()
    args.output.mkdir(parents=True, exist_ok=True)
    model_file = args.output / "cutoff-model.json"
    model_file.write_text(json.dumps(artifact, indent=2) + "\n")
    (args.output / "evaluation.json").write_text(json.dumps(scores, indent=2) + "\n")
    if args.mlflow:
        import mlflow

        mlflow.set_experiment("lsk-curriculum-cutoff")
        with mlflow.start_run():
            mlflow.log_param("training_data_sha256", artifact["data_sha256"])
            mlflow.log_metrics(
                {name: value for name, value in scores.items() if isinstance(value, (int, float))}
            )
            mlflow.log_artifact(str(model_file))
    print(json.dumps(scores))


if __name__ == "__main__":
    main()
